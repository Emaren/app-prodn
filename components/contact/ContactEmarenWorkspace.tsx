"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";

import ContactInboxPanel from "@/components/contact/ContactInboxPanel";
import ContactRichComposer from "@/components/contact/ContactRichComposer";
import SpeedReadyMarker from "@/components/speed/SpeedReadyMarker";
import {
  mergeContactInboxPayload,
  type MergeContactInboxPayloadOptions,
} from "@/components/contact/contactInboxPayload";
import type {
  ContactChallengeActionKind,
  ContactChallengeActionState,
  ContactInboxPayload,
  ContactTextMessage,
} from "@/components/contact/types";
import { useUserAuth } from "@/context/UserAuthContext";
import { acknowledgeVisibleRead } from "./acknowledgeVisibleRead.mjs";
import { acknowledgeReceivedInbox } from "@/components/contact/acknowledgeReceivedInbox";
import {directInboxUnchanged,directSyncBaseline,type DirectSyncBaseline} from "@/components/contact/directInboxSyncClient";
import SteamLoginButton from "@/components/SteamLoginButton";
import {
  MAX_DIRECT_IMAGE_BYTES,
  MAX_DIRECT_IMAGE_LABEL,
} from "@/lib/contactInboxConfig";

type ComposerAttachment = {
  file: File;
  kind: "image" | "audio";
  previewUrl: string;
  durationSeconds: number | null;
};

const MAX_SCREENSHOT_DIMENSION = 1600;
const TARGET_SCREENSHOT_BYTES = 900_000;

function readDetail(payload: unknown) {
  if (!payload || typeof payload !== "object") {
    return null;
  }

  const detail = "detail" in payload ? payload.detail : null;
  return typeof detail === "string" ? detail : null;
}

async function optimizeScreenshotAttachment(file: File) {
  if (typeof window === "undefined") {
    return file;
  }

  if (!file.type.startsWith("image/") || file.type === "image/gif") {
    return file;
  }

  if (file.size <= TARGET_SCREENSHOT_BYTES) {
    return file;
  }

  const sourceUrl = URL.createObjectURL(file);

  try {
    const image = await new Promise<HTMLImageElement>((resolve, reject) => {
      const nextImage = new window.Image();
      nextImage.onload = () => resolve(nextImage);
      nextImage.onerror = () => reject(new Error("Screenshot preview failed."));
      nextImage.src = sourceUrl;
    });

    const sourceWidth = Math.max(1, image.naturalWidth || image.width || 1);
    const sourceHeight = Math.max(1, image.naturalHeight || image.height || 1);
    const scale = Math.min(
      1,
      MAX_SCREENSHOT_DIMENSION / sourceWidth,
      MAX_SCREENSHOT_DIMENSION / sourceHeight
    );

    const width = Math.max(1, Math.round(sourceWidth * scale));
    const height = Math.max(1, Math.round(sourceHeight * scale));
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;

    const context = canvas.getContext("2d");
    if (!context) {
      return file;
    }

    context.drawImage(image, 0, 0, width, height);

    const optimizedBlob = await new Promise<Blob | null>((resolve) => {
      canvas.toBlob(resolve, "image/webp", 0.94);
    });

    if (!optimizedBlob) {
      return file;
    }

    if (optimizedBlob.size >= file.size * 0.97) {
      return file;
    }

    const baseName = file.name.replace(/\.[^.]+$/, "") || `screenshot-${Date.now()}`;
    return new File([optimizedBlob], `${baseName}.webp`, {
      type: optimizedBlob.type || "image/webp",
      lastModified: Date.now(),
    });
  } catch (error) {
    console.warn("Screenshot optimization failed:", error);
    return file;
  } finally {
    URL.revokeObjectURL(sourceUrl);
  }
}

async function requestInbox(
  targetUid?: string | null,
  summaryOnly?: boolean,
  beforeMessageId?: number | null,
  challengeId?: number | null,
  signal?: AbortSignal
) {
  const params = new URLSearchParams();
  if (targetUid) {
    params.set("user", targetUid);
  }
  if (summaryOnly) {
    params.set("summary", "1");
  }
  if (beforeMessageId) params.set("before", String(beforeMessageId));
  if (challengeId && Number.isSafeInteger(challengeId) && challengeId > 0) {
    params.set("challenge", String(challengeId));
  }

  const response = await fetch(`/api/contact-emaren${params.size > 0 ? `?${params.toString()}` : ""}`, {
    cache: "no-store",
    signal,
  });

  const payload = (await response.json().catch(() => ({}))) as
    | ContactInboxPayload
    | { detail?: string };

  if (!response.ok) {
    throw new Error(readDetail(payload) || "Inbox failed.");
  }

  const inbox=payload as ContactInboxPayload;
  if(!signal?.aborted)void acknowledgeReceivedInbox(inbox,Boolean(summaryOnly),document.visibilityState==="visible");
  return inbox;
}

type ContactEmarenWorkspaceProps = {
  forcedTargetUid?: string | null;
  syncUrl?: boolean;
  focused?: boolean;
  forcedChallengeId?: number | null;
};

export default function ContactEmarenWorkspace({
  forcedTargetUid,
  syncUrl = true,
  focused = false,
  forcedChallengeId = null,
}: ContactEmarenWorkspaceProps = {}) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const requestedUser =
    forcedTargetUid !== undefined
      ? forcedTargetUid
      : searchParams?.get("user") ?? null;
  const { uid, isAuthenticated, loading } = useUserAuth();
  const [summaryData, setSummaryData] = useState<ContactInboxPayload | null>(null);
  const [panelData, setPanelData] = useState<ContactInboxPayload | null>(null);
  const legacyMutationsAllowed = Boolean(panelData ?? summaryData) && (panelData ?? summaryData)?.legacyMutations !== false;
  const legacyMutationsRef = useRef(false);
  useEffect(() => { legacyMutationsRef.current = legacyMutationsAllowed; }, [legacyMutationsAllowed]);
  const [selectedTargetUid, setSelectedTargetUid] = useState<string | null>(requestedUser);
  const [body, setBody] = useState("");
  const [attachment, setAttachment] = useState<ComposerAttachment | null>(null);
  const [sendPending, setSendPending] = useState(false);
  const [challengeActionState, setChallengeActionState] = useState<ContactChallengeActionState>({
    challengeId: null,
    action: null,
  });
  const [pending, setPending] = useState(false);
  const [summaryPending, setSummaryPending] = useState(false);
  const [initialLoadSettled, setInitialLoadSettled] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  useEffect(() => { setActionError(null); }, [selectedTargetUid, uid]);
  const [reactingMessageId, setReactingMessageId] = useState<number | null>(null);
  const [voiceSupported, setVoiceSupported] = useState(false);
  const [voiceRecording, setVoiceRecording] = useState(false);
  const [replyingTo, setReplyingTo] = useState<ContactTextMessage | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaChunksRef = useRef<Blob[]>([]);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const typingTimerRef = useRef<number | null>(null);
  const typingActiveRef = useRef(false);
  const selectedTargetUidRef = useRef<string | null>(requestedUser);
  const draftHydratedTargetRef = useRef<string | null>(null);
  const panelCacheRef = useRef(new Map<string, ContactInboxPayload>());
  const panelRequestIdRef = useRef(0);
  const summaryRequestIdRef = useRef(0);
  const panelAbortRef = useRef<AbortController | null>(null);
  const syncBaselineRef=useRef<DirectSyncBaseline|null>(null);
  const summaryAbortRef = useRef<AbortController | null>(null);
  const forcedChallengeTileRef = useRef<ContactInboxPayload["activeChallenge"]>(null);

  const clearAttachment = useCallback(() => {
    setAttachment((current) => {
      if (current?.previewUrl) {
        URL.revokeObjectURL(current.previewUrl);
      }
      return null;
    });
  }, []);

  const syncThreadUrl = useCallback(
    (targetUid: string | null) => {
      if (!syncUrl) return;
      const params = new URLSearchParams(searchParams?.toString() ?? "");
      if (targetUid) {
        params.set("user", targetUid);
      } else {
        params.delete("user");
      }

      const nextQuery = params.toString();
      const nextHref = nextQuery ? `${pathname}?${nextQuery}` : pathname;
      router.replace(nextHref, { scroll: false });
    },
    [pathname, router, searchParams, syncUrl]
  );

  const applySelectedTargetUid = useCallback(
    (targetUid: string | null, options?: { syncUrl?: boolean }) => {
      selectedTargetUidRef.current = targetUid;
      setSelectedTargetUid(targetUid);
      if (syncUrl && options?.syncUrl !== false) {
        syncThreadUrl(targetUid);
      }
    },
    [syncThreadUrl, syncUrl]
  );

  const normalizeForcedChallengePayload = useCallback(
    (payload: ContactInboxPayload) => {
      if (!forcedChallengeId) return payload;
      if (payload.activeChallenge?.id === forcedChallengeId) {
        forcedChallengeTileRef.current = payload.activeChallenge;
        return payload;
      }
      if (forcedChallengeTileRef.current?.id === forcedChallengeId) {
        return {
          ...payload,
          activeChallenge: forcedChallengeTileRef.current,
        };
      }
      return payload;
    },
    [forcedChallengeId]
  );

  const applyInboxPayload = useCallback(
    (
      incomingPayload: ContactInboxPayload,
      options: MergeContactInboxPayloadOptions = {}
    ) => {
      const payload = normalizeForcedChallengePayload(incomingPayload);
      const targetUid = payload.activeTargetUid;
      const cachedPayload = targetUid
        ? panelCacheRef.current.get(targetUid) ?? null
        : null;
      const cachePayload = mergeContactInboxPayload(cachedPayload, payload, options);
      if (targetUid) panelCacheRef.current.set(targetUid, cachePayload);

      setPanelData((current) => {
        const base = current?.activeTargetUid === targetUid ? current : cachePayload;
        const nextPayload = mergeContactInboxPayload(base, payload, options);
        if (targetUid) panelCacheRef.current.set(targetUid, nextPayload);
        return nextPayload;
      });
      setSummaryData(payload);
      applySelectedTargetUid(targetUid, { syncUrl: true });

      if (targetUid && draftHydratedTargetRef.current !== targetUid) {
        draftHydratedTargetRef.current = targetUid;
        setBody(payload.draft?.body ?? "");
        setReplyingTo(
          payload.draft?.replyToMessageId
            ? (cachePayload.messages.find(
                (message): message is ContactTextMessage =>
                  message.kind === "text" &&
                  message.messageId === payload.draft?.replyToMessageId
              ) ?? null)
            : null
        );
      }

      return cachePayload;
    },
    [applySelectedTargetUid, normalizeForcedChallengePayload]
  );

  const refreshSummary = useCallback(
    async (targetUid?: string | null, options?: { silent?: boolean }) => {
      if (!uid) return null;
      const silent = Boolean(options?.silent);
      const nextTargetUid = targetUid ?? selectedTargetUidRef.current ?? undefined;
      summaryAbortRef.current?.abort();
      const controller = new AbortController();
      summaryAbortRef.current = controller;
      const requestId = summaryRequestIdRef.current + 1;
      summaryRequestIdRef.current = requestId;
      if (!silent) {
        setSummaryPending(true);
        setError(null);
      }
      try {
        const payload = await requestInbox(
          nextTargetUid,
          true,
          undefined,
          forcedChallengeId,
          controller.signal
        );
        if (summaryRequestIdRef.current !== requestId) return null;
        setSummaryData(payload);
        applySelectedTargetUid(payload.activeTargetUid, { syncUrl: true });
        return payload;
      } catch (fetchError) {
        if (fetchError instanceof DOMException && fetchError.name === "AbortError") return null;
        setError(fetchError instanceof Error ? fetchError.message : "Inbox failed.");
        return null;
      } finally {
        if (!silent && summaryRequestIdRef.current === requestId) {
          setSummaryPending(false);
        }
        if (summaryRequestIdRef.current === requestId) summaryAbortRef.current = null;
      }
    },
    [applySelectedTargetUid, forcedChallengeId, uid]
  );

  const refreshPanel = useCallback(
    async (targetUid?: string | null, options?: { silent?: boolean; probe?: boolean }) => {
      if (!uid) return null;
      const silent = Boolean(options?.silent);
      const nextTargetUid = targetUid ?? selectedTargetUidRef.current ?? undefined;
      const cachedPayload = nextTargetUid
        ? panelCacheRef.current.get(nextTargetUid) ?? null
        : null;
      panelAbortRef.current?.abort();
      const controller = new AbortController();
      panelAbortRef.current = controller;
      const requestId = panelRequestIdRef.current + 1;
      panelRequestIdRef.current = requestId;
      if (!silent) {
        if (cachedPayload) setPanelData(cachedPayload);
        setPending(!cachedPayload);
        setError(null);
      }
      try {
        if(options?.probe && !forcedChallengeId && await directInboxUnchanged(syncBaselineRef.current,uid,nextTargetUid,controller.signal))return null;
        if(controller.signal.aborted || panelRequestIdRef.current!==requestId)return null;
        const payload = await requestInbox(
          nextTargetUid,
          false,
          undefined,
          forcedChallengeId,
          controller.signal
        );
        if (panelRequestIdRef.current !== requestId) return null;
        syncBaselineRef.current=directSyncBaseline(payload);
        return applyInboxPayload(payload, { mode: "refresh" });
      } catch (fetchError) {
        if (fetchError instanceof DOMException && fetchError.name === "AbortError") return null;
        setError(fetchError instanceof Error ? fetchError.message : "Inbox failed.");
        return null;
      } finally {
        if (!silent && panelRequestIdRef.current === requestId) {
          setPending(false);
        }
        if (panelRequestIdRef.current === requestId) panelAbortRef.current = null;
      }
    },
    [applyInboxPayload, forcedChallengeId, uid]
  );

  // Read ACK is a UI side effect only after the active panel has rendered.
  useEffect(() => {
    if (!uid || !panelData || !(panelData.activeTargetUid === selectedTargetUid)) return;
    let cancelled=false;
    const target=panelData.activeTargetUid;
    const isActive=()=>!cancelled && document.visibilityState==="visible" && document.hasFocus() && selectedTargetUidRef.current===target;
    const acknowledge=()=>{void acknowledgeVisibleRead({payload:panelData,viewerUid:uid,isActive}).then(committed=>{
      if(committed&&isActive())void refreshPanel(target,{silent:true});
    });};
    acknowledge();
    document.addEventListener("visibilitychange",acknowledge);
    window.addEventListener("focus",acknowledge);
    return ()=>{cancelled=true;document.removeEventListener("visibilitychange",acknowledge);window.removeEventListener("focus",acknowledge);};
  }, [panelData, selectedTargetUid, uid, refreshPanel]);

  useEffect(() => {
    if (!uid) {
      setInitialLoadSettled(false);
      return;
    }
    let cancelled = false;
    setInitialLoadSettled(false);

    typingActiveRef.current = false;
    if (typingTimerRef.current) {
      window.clearTimeout(typingTimerRef.current);
      typingTimerRef.current = null;
    }
    setBody("");
    clearAttachment();

    if (requestedUser !== selectedTargetUidRef.current) {
      selectedTargetUidRef.current = requestedUser;
      setSelectedTargetUid(requestedUser);
      setPanelData(
        requestedUser ? panelCacheRef.current.get(requestedUser) ?? null : null
      );
      setSummaryData((current) =>
        current
          ? {
              ...current,
              activeTargetUid: requestedUser,
            }
          : current
      );
    }

    (async () => {
      const initialTargetUid = requestedUser ?? selectedTargetUidRef.current ?? null;
      try {
        await refreshPanel(initialTargetUid, { silent: false });
      } finally {
        if (!cancelled) {
          setInitialLoadSettled(true);
        }
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [clearAttachment, refreshPanel, requestedUser, uid]);

  useEffect(() => {
    if (!uid) return;
    // SSE is process-local; a healthy connection can still miss another
    // worker's commit. Reconcile the visible thread without overlapping reads.
    const reconcile = (probe=false) => {
      if (document.visibilityState !== "visible") return;
      if (selectedTargetUidRef.current) {
        if (!panelAbortRef.current) void refreshPanel(undefined, { silent: true, probe });
      } else if (!summaryAbortRef.current) {
        void refreshSummary(undefined, { silent: true });
      }
    };
    const interval = window.setInterval(() => reconcile(true), selectedTargetUid ? 5_000 : 60_000);
    const reconnect=()=>reconcile(false);
    document.addEventListener("visibilitychange", reconnect);
    window.addEventListener("online", reconnect);

    return () => {
      window.clearInterval(interval);
      document.removeEventListener("visibilitychange", reconnect);
      window.removeEventListener("online", reconnect);
    };
  }, [refreshPanel, refreshSummary, selectedTargetUid, uid]);

  useEffect(() => {
    if (!uid) return;
    const events = new EventSource("/api/contact-emaren/events");
    let refreshTimer: number | null = null;
    let refreshActive = false;
    events.onmessage = (event) => {
      let payload: { type?: string; targetUid?: string | null };
      try {
        payload = JSON.parse(event.data || "{}") as typeof payload;
      } catch {
        return;
      }
      // A reconnect can follow missed commits; reconcile from authenticated history.
      refreshActive ||= Boolean(selectedTargetUidRef.current &&
        (!payload.targetUid || payload.targetUid === selectedTargetUidRef.current));
      if (refreshTimer !== null) return;
      refreshTimer = window.setTimeout(() => {
        refreshTimer = null;
        const active = refreshActive;
        refreshActive = false;
        if (active && selectedTargetUidRef.current) {
          void refreshPanel(undefined, { silent: true });
        } else {
          void refreshSummary(undefined, { silent: true });
        }
      }, 80);
    };
    return () => {
      events.close();
      if (refreshTimer) window.clearTimeout(refreshTimer);
    };
  }, [refreshPanel, refreshSummary, uid]);

  useEffect(() => {
    return () => {
      panelAbortRef.current?.abort();
      summaryAbortRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    const targetUid = selectedTargetUidRef.current;
    if (!legacyMutationsAllowed || !targetUid || draftHydratedTargetRef.current !== targetUid) return;
    const timer = window.setTimeout(() => {
      if (!legacyMutationsRef.current || selectedTargetUidRef.current !== targetUid) return;
      void fetch("/api/contact-emaren", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "save_draft",
          targetUid,
          body,
          replyToMessageId: replyingTo?.messageId ?? null,
        }),
      });
    }, 500);
    return () => window.clearTimeout(timer);
  }, [body, replyingTo?.messageId, legacyMutationsAllowed]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    setVoiceSupported(
      typeof window.MediaRecorder !== "undefined" &&
        Boolean(navigator.mediaDevices?.getUserMedia)
    );
  }, []);

  useEffect(() => {
    return () => {
      clearAttachment();
      if (typingTimerRef.current) {
        window.clearTimeout(typingTimerRef.current);
      }
      if (mediaStreamRef.current) {
        mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      }
    };
  }, [clearAttachment]);

  async function sendTypingState(isTyping: boolean) {
    if (!legacyMutationsRef.current || !selectedTargetUid) return;

    try {
      await fetch("/api/contact-emaren", {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          action: "set_typing",
          targetUid: selectedTargetUid,
          isTyping,
        }),
      });
      typingActiveRef.current = isTyping;
    } catch (typingError) {
      console.warn("Typing state failed:", typingError);
    }
  }

  function scheduleTypingState(nextValue: string) {
    if (!selectedTargetUid) return;

    const hasText = nextValue.trim().length > 0;
    if (typingTimerRef.current) {
      window.clearTimeout(typingTimerRef.current);
    }

    if (!hasText) {
      if (typingActiveRef.current) {
        void sendTypingState(false);
      }
      return;
    }

    if (!typingActiveRef.current) {
      void sendTypingState(true);
    }

    typingTimerRef.current = window.setTimeout(() => {
      void sendTypingState(false);
    }, 2500);
  }

  async function performInboxAction(
    action: Record<string, unknown>,
    options?: { expectPayload?: boolean }
  ) {
    if (!legacyMutationsRef.current) throw new Error("This inbox action is unavailable in the current profile.");
    const actionTarget = selectedTargetUidRef.current;
    const response = await fetch("/api/contact-emaren", {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        targetUid: selectedTargetUid,
        ...action,
      }),
    });

    const payload = (await response.json().catch(() => ({}))) as
      | ContactInboxPayload
      | { detail?: string; ok?: boolean };

    if (!response.ok) {
      throw new Error(readDetail(payload) || "Inbox action failed.");
    }

    if (options?.expectPayload === false) {
      return payload;
    }

    const nextPayload = payload as ContactInboxPayload;
    if (action.action === "edit_message" && (selectedTargetUidRef.current !== actionTarget ||
        nextPayload.activeTargetUid !== actionTarget || !Array.isArray(nextPayload.messages))) {
      throw new Error("Edit result could not be confirmed in this conversation.");
    }
    const removedMessageId =
      action.action === "delete_message" && typeof action.messageId === "number"
        ? action.messageId
        : null;
    applyInboxPayload(nextPayload, {
      mode: "refresh",
      removeMessageIds: removedMessageId ? [removedMessageId] : undefined,
    });
    return payload;
  }

  async function handleAttachScreenshot(file: File | null) {
    if (!file) return;

    clearAttachment();
    const preparedFile = await optimizeScreenshotAttachment(file);
    if (preparedFile.size > MAX_DIRECT_IMAGE_BYTES) {
      setError(`Screenshots must be ${MAX_DIRECT_IMAGE_LABEL} or smaller.`);
      return;
    }

    setError(null);
    const previewUrl = URL.createObjectURL(preparedFile);
    setAttachment({
      file: preparedFile,
      kind: "image",
      previewUrl,
      durationSeconds: null,
    });
  }

  async function handleToggleVoiceRecording() {
    if (voiceRecording) {
      mediaRecorderRef.current?.stop();
      setVoiceRecording(false);
      return;
    }

    if (!voiceSupported) {
      setError("Voice mode is not supported in this browser.");
      return;
    }

    clearAttachment();
    setError(null);

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;
      mediaChunksRef.current = [];

      const recorder = new MediaRecorder(stream);
      let startedAt = Date.now();

      recorder.addEventListener("dataavailable", (event) => {
        if (event.data.size > 0) {
          mediaChunksRef.current.push(event.data);
        }
      });

      recorder.addEventListener("stop", () => {
        const blob = new Blob(mediaChunksRef.current, {
          type: recorder.mimeType || "audio/webm",
        });
        const previewUrl = URL.createObjectURL(blob);
        const file = new File([blob], `voice-note-${Date.now()}.webm`, {
          type: blob.type || "audio/webm",
        });

        setAttachment({
          file,
          kind: "audio",
          previewUrl,
          durationSeconds: Math.max(1, Math.round((Date.now() - startedAt) / 1000)),
        });

        stream.getTracks().forEach((track) => track.stop());
        mediaStreamRef.current = null;
      });

      mediaRecorderRef.current = recorder;
      recorder.start();
      setVoiceRecording(true);
      startedAt = Date.now();
    } catch (recordError) {
      setVoiceRecording(false);
      setError(recordError instanceof Error ? recordError.message : "Could not start voice mode.");
    }
  }

  const mediaRetryRef = useRef<{file:File;body:string;target:string|null;reply:number|null;key:string}|null>(null);
  async function handleSend() {
    if (!body.trim() && !attachment) return;

    const optimisticKey = `optimistic-${Date.now()}-${Math.random().toString(36).slice(2)}`;
    const optimisticMessage: ContactTextMessage | null = panelData?.viewer ? {
      id: optimisticKey,
      messageId: -Date.now(),
      kind: "text",
      createdAt: new Date().toISOString(),
      sender: { uid: panelData.viewer.uid, displayName: panelData.viewer.displayName, isAdmin: panelData.viewer.isAdmin, badges: [] },
      receipt: { status: "sending", deliveredAt: null, readAt: null },
      body,
      attachment: attachment ? { kind: attachment.kind, name: attachment.file.name, mimeType: attachment.file.type, url: attachment.previewUrl, durationSeconds: attachment.durationSeconds } : null,
      reactions: [],
      sharedLobbyMessageId: null,
      replyTo: replyingTo ? {
        messageId: replyingTo.messageId,
        senderName: replyingTo.sender.displayName,
        body: replyingTo.body || replyingTo.transcription || "Attachment",
        attachment: replyingTo.attachment,
      } : null,
      isPinned: false,
      editedAt: null,
      transcription: null,
      transcriptionStatus: null,
      translations: [],
      replayCard: null,
      optimisticKey,
    } : null;
    if (optimisticMessage) {
      setPanelData((current) => current ? { ...current, messages: [...current.messages, optimisticMessage] } : current);
    }
    setSendPending(true);
    setError(null);
    try {
      const formData = new FormData();
      formData.set("body", body);
      if (selectedTargetUid) {
        formData.set("targetUid", selectedTargetUid);
      }
      if (replyingTo) formData.set("replyToMessageId", String(replyingTo.messageId));
      if (attachment) {
        const target=selectedTargetUid ?? null;
        const reply=replyingTo?.messageId ?? null;
        const previous=mediaRetryRef.current;
        if(!previous || previous.file!==attachment.file || previous.body!==body ||
            previous.target!==target || previous.reply!==reply) {
          mediaRetryRef.current={file:attachment.file,body,target,reply,key:crypto.randomUUID().replace(/-/g,"")};
        }
        formData.set("requestKey",mediaRetryRef.current!.key);
        formData.set("attachment", attachment.file);
        if (attachment.durationSeconds) {
          formData.set("attachmentDurationSeconds", String(attachment.durationSeconds));
        }
      }

      // Text-only sends use bounded JSON so R25's separately reviewed
      // nonfinancial writer can accept them without opening media uploads.
      const response = await fetch("/api/contact-emaren", attachment
        ? { method: "POST", body: formData }
        : {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              body,
              targetUid: selectedTargetUid || null,
              replyToMessageId: replyingTo?.messageId ?? null,
            }),
          });

      const payload = (await response.json().catch(() => ({}))) as
        | ContactInboxPayload
        | { detail?: string };

      if (!response.ok) {
        throw new Error(readDetail(payload) || "Message failed.");
      }
      if ("persisted" in payload && payload.persisted === true) {
        mediaRetryRef.current=null;
        setPanelData(current=>current?{...current,messages:current.messages.filter(message=>message.kind!=="text"||message.optimisticKey!==optimisticKey)}:current);
        void refreshPanel(undefined,{silent:true});
        setBody("");
        setReplyingTo(null);
        clearAttachment();
        setError("Message saved. Readback is unavailable; check history before retrying.");
        return;
      }

      mediaRetryRef.current=null;
      void sendTypingState(false);
      setBody("");
      setReplyingTo(null);
      clearAttachment();
      const nextPayload = payload as ContactInboxPayload;
      applyInboxPayload(nextPayload, {
        mode: "refresh",
        dropOptimistic: true,
      });
    } catch (sendError) {
      setError(sendError instanceof Error ? sendError.message : "Message failed.");
      setPanelData((current) => current ? { ...current, messages: current.messages.map((message) => message.kind === "text" && message.optimisticKey === optimisticKey ? { ...message, receipt: { status: "failed", deliveredAt: null, readAt: null } } : message) } : current);
    } finally {
      setSendPending(false);
    }
  }

  async function handleLoadOlder() {
    const before = panelData?.messagePage.beforeMessageId;
    const target = selectedTargetUidRef.current;
    if (!before || !target) return false;
    const older = await requestInbox(
      target,
      false,
      before,
      forcedChallengeId
    );
    if (selectedTargetUidRef.current !== target || older.activeTargetUid !== target) {
      return false;
    }
    applyInboxPayload(older, { mode: "prepend" });
    return true;
  }

  async function handleChallengeAction(payload: {
    challengeId: number;
    action: ContactChallengeActionKind;
    scheduledAt?: string;
    challengeNote?: string;
    wagerAmountWolo?: number;
    guaranteeAmountWolo?: number;
    fundingTxHash?: string;
    fundingWalletAddress?: string;
  }) {
    setChallengeActionState({
      challengeId: payload.challengeId,
      action: payload.action,
    });
    setError(null);

    try {
      const response = await fetch(`/api/challenges/${payload.challengeId}`, {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          action: payload.action,
          scheduledAt: payload.scheduledAt,
          challengeNote: payload.challengeNote,
          wagerAmountWolo: payload.wagerAmountWolo,
          guaranteeAmountWolo: payload.guaranteeAmountWolo,
          fundingTxHash: payload.fundingTxHash,
          fundingWalletAddress: payload.fundingWalletAddress,
        }),
      });

      const nextPayload = (await response.json().catch(() => ({}))) as { detail?: string };
      if (!response.ok) {
        throw new Error(readDetail(nextPayload) || "Challenge action failed.");
      }

      await refreshPanel(selectedTargetUid);
    } catch (challengeError) {
      const message = challengeError instanceof Error ? challengeError.message : "Challenge action failed.";
      setError(message);
      throw new Error(message);
    } finally {
      setChallengeActionState({
        challengeId: null,
        action: null,
      });
    }
  }

  const unfilteredDisplayData = panelData ?? summaryData;
  const focusedTargetUid =
    forcedTargetUid ?? unfilteredDisplayData?.activeTargetUid ?? selectedTargetUid;
  const displayData =
    focused && unfilteredDisplayData
      ? {
          ...unfilteredDisplayData,
          summaries: focusedTargetUid
            ? unfilteredDisplayData.summaries.filter(
                (summary) => summary.targetUid === focusedTargetUid
              )
            : [],
        }
      : unfilteredDisplayData;

  if (loading) {
    return (
      <div className="flex h-full min-h-0 flex-col justify-center rounded-[1.75rem] border border-white/10 bg-slate-950/70 px-5 py-8 text-white sm:px-6 sm:py-10">
        Loading your direct line...
      </div>
    );
  }

  if (!isAuthenticated) {
    return (
      <>
        <SpeedReadyMarker route="/contact-emaren" />
        <div className="flex h-full min-h-0 flex-col justify-center rounded-[1.75rem] border border-white/10 bg-slate-950/70 px-5 py-8 text-white sm:px-6 sm:py-10">
          <div className="text-xs uppercase tracking-[0.35em] text-amber-200/70">Contact Emaren</div>
          <h1 className="mt-3 text-3xl font-semibold text-white">Sign in to message Emaren.</h1>
          <p className="mt-4 max-w-xl text-sm leading-6 text-slate-300 sm:text-base">
            Steam sign-in keeps the line personal and tied to a real AoE2HDBets identity.
          </p>
          <div className="mt-6">
            <SteamLoginButton className="rounded-full bg-amber-300 px-5 py-3 text-sm font-semibold text-slate-950 transition hover:bg-amber-200" />
          </div>
        </div>
      </>
    );
  }

  return (
    <>
      <SpeedReadyMarker route="/contact-emaren" ready={initialLoadSettled} />
      <div className="flex h-full min-h-0 max-h-full flex-col overflow-hidden">
        <ContactInboxPanel
        data={displayData}
        loading={summaryPending && !displayData ? true : pending}
        error={error}
        actionError={actionError}
        body={body}
        sendPending={sendPending}
        mode="page"
        reactingMessageId={reactingMessageId}
        onBodyChange={(value) => {
          setBody(value);
          scheduleTypingState(value);
        }}
        onInboxAction={async (action) => {
          const target = selectedTargetUidRef.current;
          setActionError(null);
          try {
            await performInboxAction(action);
            return selectedTargetUidRef.current === target;
          } catch (actionError) {
            if (selectedTargetUidRef.current === target) setActionError(actionError instanceof Error ? actionError.message : "Inbox action failed.");
            return false;
          }
        }}
        onChallengeAction={(payload) => {
          void handleChallengeAction(payload);
        }}
        challengeActionState={challengeActionState}
        onToggleReaction={async (messageId, emoji) => {
          const target = selectedTargetUidRef.current;
          setReactingMessageId(messageId);
          setActionError(null);
          try {
            await performInboxAction({ action: "toggle_reaction", messageId, emoji });
          } catch (reactionError) {
            if (selectedTargetUidRef.current === target) setActionError(reactionError instanceof Error ? reactionError.message : "Reaction failed.");
          } finally {
            setReactingMessageId(null);
          }
        }}
        onLoadOlder={handleLoadOlder}
        onRefresh={() => refreshPanel(undefined, { silent: true }).then(() => undefined)}
        replyingTo={replyingTo}
        onReply={(message) => setReplyingTo(message)}
        onCancelReply={() => setReplyingTo(null)}
        onRetryOptimistic={(message) => {
          setPanelData((current) => current ? { ...current, messages: current.messages.filter((item) => item.id !== message.id) } : current);
          void handleSend();
        }}
        onSelectConversation={(targetUid) => {
          void sendTypingState(false);
          setBody("");
          setReplyingTo(null);
          draftHydratedTargetRef.current = null;
          clearAttachment();
          setPanelData(panelCacheRef.current.get(targetUid) ?? null);
          applySelectedTargetUid(targetUid, { syncUrl: true });
          setSummaryData((current) =>
            current
              ? {
                  ...current,
                  activeTargetUid: targetUid,
                }
              : current
          );
          void refreshPanel(targetUid, {
            silent: panelCacheRef.current.has(targetUid),
          });
        }}
        onSend={() => {
          void handleSend();
        }}
        richComposer={
          <ContactRichComposer
            body={body}
            sendPending={sendPending}
            unavailableReason={displayData?.unavailableReason ?? null}
            counterpartName={displayData?.activeCounterpart?.displayName ?? null}
            attachment={
              attachment
                ? {
                    kind: attachment.kind,
                    name: attachment.file.name,
                    previewUrl: attachment.previewUrl,
                    durationSeconds: attachment.durationSeconds,
                  }
                : null
            }
            voiceSupported={voiceSupported}
            voiceRecording={voiceRecording}
            onBodyChange={(value) => {
              setBody(value);
              scheduleTypingState(value);
            }}
            onSend={() => {
              if (!sendPending) {
                void handleSend();
              }
            }}
            onAttachScreenshot={(file) => {
              void handleAttachScreenshot(file);
            }}
            onClearAttachment={clearAttachment}
            onToggleVoiceRecording={() => {
              void handleToggleVoiceRecording();
            }}
          />
        }
        />
      </div>
    </>
  );
}
