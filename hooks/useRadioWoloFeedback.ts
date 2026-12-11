"use client";

import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";

import {
  RADIO_WOLO_LISTENER_HEARTBEAT_MS,
} from "@/lib/radioWoloFeedbackPolicy";
import {
  readOrCreateBrowserVisitorId,
} from "@/lib/browserVisitorId";
import {
  getTrafficCorrelationIds,
} from "@/lib/speed/clientIds";

import { useUserAuth } from "@/context/UserAuthContext";
import { radioRatingBinding, ratingAckMatches, readBoundRating } from "@/lib/radioWoloRatingAck";

const FEEDBACK_URL =
  "/api/radio/feedback";

async function postFeedback(
  body: Record<
    string,
    unknown
  >,
) {
  const response =
    await fetch(
      FEEDBACK_URL,
      {
        method: "POST",
        credentials:
          "same-origin",
        cache: "no-store",
        keepalive: true,
        headers: {
          "Content-Type":
            "application/json",
        },
        body:
          JSON.stringify(
            {
              ...body,
              ...(
                typeof window !== "undefined"
                  ? (() => {
                      const ids =
                        getTrafficCorrelationIds();

                      return {
                        trafficVisitorId:
                          ids.trafficVisitorId,
                        trafficSessionId:
                          ids.trafficSessionId,
                      };
                    })()
                  : {}
              ),
            },
          ),
      },
    );

  if (!response.ok) {
    const payload =
      (await response
        .json()
        .catch(
          () => ({}),
        )) as {
        detail?: string;
      };

    throw new Error(
      payload.detail ||
        `Radio feedback returned ${response.status}.`,
    );
  }

  return response.json();
}

export function useRadioWoloFeedback(
  input: {
    trackKey:
      | string
      | null;
    stationStartedAt: string | null;
    stationAuthenticated: boolean | null;
    soundEnabled:
      boolean;
    ratingEnabled:
      boolean;
  },
) {
  // Account context only invalidates rating UI; playback and listener signals
  // retain their existing server-driven authorization and lifecycle.
  const { user, uid, loading: authLoading } = useUserAuth();
  const ratingActorKey = authLoading || (user?.uid ?? null) !== uid ||
    input.stationAuthenticated !== Boolean(user?.uid)
    ? null : user?.uid ? "user:" + user.uid : "guest";
  const [
    listenerId,
    setListenerId,
  ] =
    useState<string | null>(
      null,
    );

  const [
    rating,
    setRating,
  ] =
    useState<
      number | null
    >(null);

  const [
    ratingSaving,
    setRatingSaving,
  ] =
    useState(false);

  const [
    ratingError,
    setRatingError,
  ] =
    useState<string | null>(
      null,
    );

  const previousSoundEnabledRef =
    useRef(false);

  const initializedListenerRef =
    useRef<string | null>(
      null,
    );

  const ratingLoadSequenceRef =
    useRef(0);

  const ratingMutationRef =
    useRef(0);

  const ratingQueueRef =
    useRef<Promise<void>>(
      Promise.resolve(),
    );

  useEffect(() => {
    setListenerId(
      readOrCreateBrowserVisitorId(),
    );
  }, []);

  const sendSignal =
    useCallback(
      (
        event:
          | "on"
          | "off"
          | "heartbeat",
      ) => {
        if (!listenerId) {
          return Promise.resolve();
        }

        return postFeedback({
          listenerId,
          event,
        }).then(
          () => undefined,
        ).catch(
          () => undefined,
        );
      },
      [listenerId],
    );

  const interactionRef =
    useRef<{
      kind: string;
      at: number;
    }>({
      kind: "",
      at: 0,
    });

  const noteInteraction =
    useCallback(
      (
        kind:
          | "player"
          | "volume"
          | "appearance"
          | "autoplay",
      ) => {
        if (!listenerId) {
          return;
        }

        const now =
          Date.now();

        if (
          interactionRef.current
            .kind === kind &&
          now -
            interactionRef.current
              .at <
            1_500
        ) {
          return;
        }

        interactionRef.current = {
          kind,
          at: now,
        };

        void postFeedback({
          listenerId,
          event: "interact",
          interaction: kind,
        }).catch(
          () => undefined,
        );
      },
      [listenerId],
    );

  useEffect(() => {
    if (!listenerId) {
      return;
    }

    const initial =
      initializedListenerRef
        .current !==
      listenerId;

    initializedListenerRef.current =
      listenerId;

    const previous =
      previousSoundEnabledRef
        .current;

    previousSoundEnabledRef.current =
      input.soundEnabled;

    if (initial) {
      if (input.soundEnabled) {
        void sendSignal(
          "on",
        );
      }

      return;
    }

    if (
      input.soundEnabled &&
      !previous
    ) {
      void sendSignal(
        "on",
      );

      return;
    }

    if (
      !input.soundEnabled &&
      previous
    ) {
      void sendSignal(
        "off",
      );
    }
  }, [
    input.soundEnabled,
    listenerId,
    sendSignal,
  ]);

  useEffect(() => {
    if (
      !listenerId ||
      !input.soundEnabled
    ) {
      return;
    }

    const timer =
      window.setInterval(
        () => {
          void sendSignal(
            "heartbeat",
          );
        },
        RADIO_WOLO_LISTENER_HEARTBEAT_MS,
      );

    return () => {
      window.clearInterval(
        timer,
      );
    };
  }, [
    input.soundEnabled,
    listenerId,
    sendSignal,
  ]);

  useEffect(() => {
    if (!listenerId) {
      return;
    }

    const handlePageHide =
      () => {
        if (
          !previousSoundEnabledRef
            .current
        ) {
          return;
        }

        void postFeedback({
          listenerId,
          event: "off",
        }).catch(
          () => undefined,
        );
      };

    window.addEventListener(
      "pagehide",
      handlePageHide,
    );

    return () => {
      window.removeEventListener(
        "pagehide",
        handlePageHide,
      );
    };
  }, [listenerId]);

  const ratingGenerationRef = useRef(0);
  const ratingReadyRef = useRef(false);
  const [ratingReady, setRatingReady] = useState(false);
  const committedRatingRef = useRef<number | null>(null);
  const binding = radioRatingBinding(input.trackKey, input.stationStartedAt);
  const assetPublicId = binding?.expectedAssetPublicId ?? null;
  const stationStartedAt = binding?.expectedStationStartedAt ?? null;

  // Invalidate in commit phase, before an old async completion can repaint a
  // different track. Also invalidate on panel close or component unmount.
  useLayoutEffect(() => {
    ++ratingGenerationRef.current;
    ++ratingMutationRef.current;
    ++ratingLoadSequenceRef.current;
    committedRatingRef.current = null;
    ratingReadyRef.current = false;
    setRatingReady(false);
    setRating(null);
    setRatingSaving(false);
    setRatingError(null);
    return () => { ++ratingGenerationRef.current; };
  }, [listenerId, input.ratingEnabled, ratingActorKey, assetPublicId, stationStartedAt]);

  useEffect(() => {
    if (!input.ratingEnabled || !ratingActorKey || !listenerId || !assetPublicId || !stationStartedAt) return;
    const generation = ratingGenerationRef.current;
    const sequence = ++ratingLoadSequenceRef.current;
    const mutation = ratingMutationRef.current;
    const expected = { expectedAssetPublicId: assetPublicId, expectedStationStartedAt: stationStartedAt };
    const query = new URLSearchParams({listenerId, ...expected});
    const current = () => generation === ratingGenerationRef.current &&
      sequence === ratingLoadSequenceRef.current && mutation === ratingMutationRef.current;
    void fetch(FEEDBACK_URL + "?" + query.toString(), {
      method: "GET", credentials: "same-origin", cache: "no-store",
      headers: { Accept: "application/json" },
    }).then(async response => {
      if (!response.ok) throw new Error("Radio rating returned " + response.status + ".");
      const result = readBoundRating(await response.json(), expected);
      if (!result) throw new Error("Radio rating response was not bound to this track.");
      if (current()) {
        committedRatingRef.current = result.rating;
        ratingReadyRef.current = true;
        setRatingReady(true);
        setRating(result.rating);
      }
    }).catch(error => {
      if (current()) setRatingError(error instanceof Error ? error.message : "Rating unavailable.");
    });
  }, [input.ratingEnabled, ratingActorKey, listenerId, assetPublicId, stationStartedAt]);

  const saveRating = useCallback((nextRating: number) => {
    if (!input.ratingEnabled || !ratingActorKey || !listenerId || !assetPublicId || !stationStartedAt ||
        !Number.isInteger(nextRating) || nextRating < 1 || nextRating > 10) return;
    if (!ratingReadyRef.current) return;
    const generation = ratingGenerationRef.current;
    const mutation = ++ratingMutationRef.current;
    const expected = { expectedAssetPublicId: assetPublicId, expectedStationStartedAt: stationStartedAt };
    setRating(nextRating);
    setRatingSaving(true);
    setRatingError(null);

    const job = ratingQueueRef.current.catch(() => undefined).then(async () => {
      if (generation !== ratingGenerationRef.current || !ratingReadyRef.current) return;
      const ack: unknown = await postFeedback({listenerId, event:"rate", rating:nextRating, ...expected});
      if (!ratingAckMatches(ack, expected, nextRating)) throw new Error("Radio rating was not committed for this track.");
      if (generation === ratingGenerationRef.current) committedRatingRef.current = nextRating;
    });
    ratingQueueRef.current = job.then(() => undefined, () => undefined);
    const current = () => generation === ratingGenerationRef.current && mutation === ratingMutationRef.current;
    void job.then(() => {
      if (current()) { setRatingSaving(false); setRatingError(null); }
    }, error => {
      if (current()) {
        setRating(committedRatingRef.current);
        setRatingSaving(false);
        setRatingError(error instanceof Error ? error.message : "Rating save failed.");
      }
    });
  }, [input.ratingEnabled, ratingActorKey, listenerId, assetPublicId, stationStartedAt]);

  return {
    listenerId,
    rating,
    ratingSaving,
    ratingReady,
    ratingError,
    saveRating,
    noteInteraction,
  };
}
