#!/usr/bin/env python3
"""PRODUCT source/output authorization. Policy control, NOT an OS/DB/network sandbox.

No task payload is executed by this module. No directory or artifact is created.
The CLI checks the exact checked-out source and changed paths before CI continues.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys

ORIGINS = {
    "Emaren/app-prodn": {
        "https://github.com/Emaren/app-prodn",
        "https://github.com/Emaren/app-prodn.git",
        "git@github.com:Emaren/app-prodn.git",
    },
    "Emaren/kingdom-traders": {
        "https://github.com/Emaren/kingdom-traders",
        "https://github.com/Emaren/kingdom-traders.git",
        "git@github.com:Emaren/kingdom-traders.git",
    },
}
APPROVED_SOURCE = {
    "scripts/product_boundary_guard.py",
    "scripts/product_signed_promotion_gate.py",
    "tests/test_product_boundary_guard.py",
    ".github/workflows/product-boundary.yml",
}
# Single independently inspectable executable-source admission; this is NOT a
# wildcard scripts/ allowance. Future source bytes/base require new review.
EXACT_REVIEWED_SCRIPT = "scripts/kingdom_index_source_audit.mjs"
EXACT_REVIEWED_BASE = "3933f695ec48d4e2cab68e93194b745fab2e4b7d"
EXACT_REVIEWED_SHA256 = "185defe7f93ea39bf1829b7a8eaf4a48f050b50d40ad1438c9be9ca468326a01"
# Existing source history stays admitted ONLY at its former exact base/hash.
# Factory V1 adds one source-reviewed inventory entry, no script wildcard.
EXACT_REVIEWED_FACTORY_BASE = "9f7b56f536ba51b4678ac43baebfae140ada6479"
EXACT_REVIEWED_FACTORY_SHA256 = "bb613ddbd9203f5ad5f2f19be8521db2dc64e03e36e7e4872da0f2b01c1beab8"
# Next dynamic route segments are deliberately NOT admitted by the general
# path grammar. This is one reviewed, immutable route blob and one exact base.
EXACT_REVIEWED_DYNAMIC_ROUTE = "app/api/media-assets/[kind]/[target]/route.ts"
EXACT_REVIEWED_DYNAMIC_BASE = "753c3631a12483c70e1538ccc3b087839677ff9d"
EXACT_REVIEWED_DYNAMIC_SHA256 = "bb1433119e955fd4e7bf9c6d2ecdcb64b0566ed01eef203d9fc224e1b5ba7243"
# Explicit owner-authorized PRODUCT Deployment OS source admission. These four
# SHA256-pinned scripts were reviewed as one source-bound set against the exact
# R1 canonical main base. This grants code REVIEW ONLY, not root execution or
# any extension of authorize_task / the actual 3032 admission boundary.
EXACT_REVIEWED_DEPLOYMENT_OS_BASE = "6f413a39864c7f54f3e3574150ca396819702416"
EXACT_REVIEWED_DEPLOYMENT_OS_SOURCE = {
    "scripts/aoe2_product_release.py":
        "7b772e89781b1d09879866bf375e51ba873af22c579dfb73f6f45795379bf218",
    "scripts/aoe2_product_release_ledger.py":
        "d452f3b0fc31641beeab9ee4df5e6f29a64289faa3f25aa3fca46b60bda83bd9",
    "scripts/aoe2_product_release_transport.py":
        "2a5563f3b7a846839edfbccf8293a8bea4d65d9c32bc4e00bb7eed40074b4894",
    "scripts/aoe2_product_retention.py":
        "a169f1ddd6c541e45c05b3792750931e9ddfa6164399aabe998dc724924e53ae",
}
# F1 exact-source review, additive to the frozen historical R1 admission above.
# This is source admission only, NOT a production root install or owner permit.
# No script wildcard, source identity and base remain strictly pinned.
EXACT_REVIEWED_DEPLOYMENT_OS_F1_BASE = "1b6e36e2bf4b823b9192488f12074798232c22ab"
EXACT_REVIEWED_DEPLOYMENT_OS_F1_SOURCE = {
    'scripts/aoe2_product_release.py': 'b05d84de19ee5d28b637e916f9b678556719a3225ad42e356e18897eb1642dc4',
    'scripts/aoe2_product_release_ledger.py': 'd452f3b0fc31641beeab9ee4df5e6f29a64289faa3f25aa3fca46b60bda83bd9',
    'scripts/aoe2_product_release_transport.py': '1acc38ea67ec2f90ce7356541aa986515ab0fe1386292ef06a9f9010222d330a',
    'scripts/aoe2_product_retention.py': 'a169f1ddd6c541e45c05b3792750931e9ddfa6164399aabe998dc724924e53ae',
    'scripts/run_python_contract.py': '46152c770ea9fa63bd4187e12db9a7977450187e8097bbbcfa4a650732bc9657',
    'scripts/run_test_contract.py': '9ba61bcc1cc1c5edb8f2742dbad4b88aeef1e876ad2b5776abe5c5a830ef51bf',
}
# WE2/B exact reviewed protected-browser census admission for the canonical
# 2026-11-15 PRODUCT base. This is only a single immutable script blob; it does
# not authorize its execution, B signing, a new route, financial access, or
# arbitrary scripts. Next script byte/base change requires another review.
EXACT_REVIEWED_B_BROWSER_SCRIPT = "scripts/aoe2_r25_g_browser_acceptance.py"
EXACT_REVIEWED_B_BROWSER_BASE = "f436d6f3c1a04308e33b17db4a69c25a2d925fcf"
EXACT_REVIEWED_B_BROWSER_SHA256 = "0a5c7e1ae073da09e1d20c11aa3467c99dac701ebe39af43ca9673a58cd2cd11"
# One owner-attended B/OS admission for the *exact reviewed* 2026-11-16
# appearance transport guard. Neither the B branch nor scripts are wildcarded.
# A new base/guard byte requires a separately reviewed new policy change.
EXACT_REVIEWED_B_EMBER_BRANCH = "session-b/ember-november-polish-20261116"
EXACT_REVIEWED_B_EMBER_BASE = "d36e9f98e44b0a4de438c5cc623706873c333ca5"
EXACT_REVIEWED_B_EMBER_GUARD = "scripts/r25_b_guard_production_v1.cjs"
EXACT_REVIEWED_B_EMBER_SHA256 = "8edbc84bcb02933ca6955a9abe7f417172247108be8f8ecd91985355e181f6f1"

# WE3 Q09/Q17 40-link PAPER menu: one exact immutable Chrome acceptance
# source, only for the original reviewed #1415 branch and canonical base.
# This is a SOURCE REVIEW CANDIDATE, not a second reviewer endorsement,
# root permission or live website deployment authority. No wildcard scripts.
EXACT_REVIEWED_KINGDOM_MENU_BRANCH = "session-c/we3-kingdom-traders-menu-visibility-20261118"
EXACT_REVIEWED_KINGDOM_MENU_BASE = "81640c7d834c252fb1680190b3f431bd4beb3e58"
EXACT_REVIEWED_KINGDOM_MENU_SCRIPT = "scripts/r25_public_kingdom_menu_chrome.cjs"
EXACT_REVIEWED_KINGDOM_MENU_SHA256 = "c75151d78d67f0c83ac6b79d568e252630fe3f154a2f7df1d1a049edaeaface2"

# C/WE1 one-object Prisma DOCUMENT review. Never permits schema/migrations/SQL.
# This exact reviewed payload is a schema REFERENCE, not a DB write permit.
EXACT_C_PRISMA_DOC_PATH = "prisma/README.md"
EXACT_C_PRISMA_DOC_BRANCH = "session-c/we1-prisma-readme-protected-review-20261122"
EXACT_C_PRISMA_DOC_BASE = "6f900b1e7bf9ed96486bebdb6b17624b14c1a942"
EXACT_C_PRISMA_DOC_SHA256 = "3d19ba793326f3d03e1509ae1ce6e0d39ac832570b125f4ef3f1734343613816"
EXACT_C_PRISMA_DOC_TEST_SHA256 = "fde644a3adbf3b7a4d9bd26de66ffa5387b6cf93680b6d6d7ada4f8c13e45afc"
EXACT_C_PRISMA_WE3_DOC_SHA256 = {
    "DEPLOY.md": "7d4cce17f73e83257a7dc7488c11cee8a37f7be178f9e1b9de00a8641eba9b6b",
    "docs/PARSER_OBSERVATORY.md": "4002ace1b36a2ffbb18985df402c8382a7cac41a5b959f3b6db89479e0d07171",
    "docs/WAR_ROOM_FORUM.md": "e0fdc110a01c2eb05ee833d952cb6323dc12b5d5f5ffaab05cb4803a73526612",
}
EXACT_C_PRISMA_DOC_REQUIRED = frozenset({
    EXACT_C_PRISMA_DOC_PATH,
    "scripts/product_boundary_guard.py",
    "tests/test_c_prisma_doc_admission.py",
}) | frozenset(EXACT_C_PRISMA_WE3_DOC_SHA256)
EXACT_C_PRISMA_DOC_OPTIONAL_DOCSV2 = frozenset({
    "docs/DOCUMENTATION_CONTROL_PLANE.md",
    "docs/document-registry.json",
})

# C/WE1 one exact, nonexecuting Scan OS catalog/planner admission.
# Source-only; does NOT grant scanner execution, receiver, schedule or delete.
EXACT_C_SCAN_OS_BRANCH = "session-c/we1-scan-os-exact-review-20261122"
EXACT_C_SCAN_OS_BASE = "204bf5c37560dfd705ee0b46803eec3ad396b082"
EXACT_C_SCAN_OS_HASHES = {
    "scripts/scan_os.py": "7fe37c5b934e4f912814dfa9efb6988692e37da31de3d47ca3450a49e841320a",
    "config/scan-os-catalog.v1.json": "5399ba92c6b93de08bc3f78c74847b88656d2371a5d21102035455209209e794",
    "tests/test_scan_os.py": "b6d22508eb694a5812451451a25104bff34cbd87f29c4ba073172c0cd2fa92aa",
    "tests/test_scan_os_we1_adversarial.py": "ddb268159bf89b8d7d249b618d78360d5968681e913a04c22d0254b4000bb48f",
    "tests/test_c_scan_os_source_admission.py": "a6f20d044d136f897df973ad9b7847a54b9f078ff92ac76eba1f30a7a7a810aa",
}
EXACT_C_SCAN_OS_REQUIRED = frozenset(EXACT_C_SCAN_OS_HASHES) | {
    "scripts/product_boundary_guard.py",
}
EXACT_C_SCAN_OS_OPTIONAL_DOCS = frozenset({
    "docs/DOCUMENTATION_CONTROL_PLANE.md",
    "docs/document-registry.json",
})

OUTPUT_PREFIXES = ("artifacts/product-boundary/", "reports/product-boundary/")
DENIED_NAMES = {
    "financial", "finance", "custody", "wallet_signing", "wallet-signing",
    "secrets", "credentials", "private_keys", "signer", "reviewer",
    "payout", "payouts", "settlement", "native_finance", "native-finance",
    "live_orders", "real_orders", "recovery", "owner-private-recovery",
    "financial.sql", "dockerfile", "sudoers",
}
DENIED_SUFFIXES = {".sql", ".sh", ".bash", ".zsh", ".command", ".pem", ".key", ".p12"}
DENIED_DIRS = {"prisma", "systemd", "infra", "ops", ".ssh", ".aws", ".kube"}
DENIED_TEXT = ("execute-shell", "run-arbitrary-command", "8092", "8093", "8094", "8095")
ALLOWED_TASK_ARGV = (
    ("python3", "-I", "-B", "scripts/product_boundary_guard.py", "--check"),
    ("python3", "-I", "-B", "-m", "unittest", "discover", "-s", "tests",
     "-p", "test_product_boundary_guard.py", "-v"),
)
SHA = re.compile(r"^[a-f0-9]{40}$")
# One WE2 protected Factory source review. The two source blobs and original
# Chronicle main base are immutable pins, not a standing release authority.
# Future controller code, new branch or base require another exact review.
EXACT_WE2_FACTORY_BRANCH = "we2/factory-v3-incident-recovery-20261119"
EXACT_WE2_FACTORY_BASE = "6da478878478d2f32ceb2efba06c8a6a2c043301"
EXACT_WE2_FACTORY_SHA256 = {
    "scripts/aoe2_product_release.py":
        "84d9a0e277595b1492d88f19e7c9829dc2896929738328ec37419c792f1f23f5",
    "docs/release/artifacts/aoe2war_product_release_controller_v3.py":
        "3ca35f437b8da2f366f3d0f84662563dd68e5d9d4caf4cd31038ec0f9145c064",
    "tests/test_product_controller_recovery.py":
        "6eda90f9e39646657916b02d07993567c694f6f49e0906afb00b400e8aebdaaf",
}
# Kingdom menu was legitimately merged as canonical main after this Factory
# controller was installed. Preserve its up-to-date reviewed documents; this
# exact replay updates ONLY the DocsV2 registry for the source baseline.
# All three root/runner/test SHA pins and negative guards stay unchanged.
EXACT_WE2_FACTORY_DOCS_REVIEW = frozenset({
    "docs/DOCUMENTATION_CONTROL_PLANE.md",
    "docs/document-registry.json",
})
EXACT_WE2_FACTORY_CHANGED = frozenset(EXACT_WE2_FACTORY_SHA256) | {
    "scripts/product_boundary_guard.py", "tests/test_product_boundary_guard.py"
} | EXACT_WE2_FACTORY_DOCS_REVIEW

# 2026-11-23: one independent DATA-transport Factory source-only review.
# This admission changes NO historical WE2 v3/retention pins; it authorizes
# review of exact source blobs only, not host installation or WEBSITE T7.
EXACT_WE2_FACTORY_DATA_BRANCH="we2/factory-data-transport-20261123"
EXACT_WE2_FACTORY_DATA_BASE="f833d7e633cee4b36f1427fa45d76081fa0796ef"
EXACT_WE2_FACTORY_DATA_PINS={
    'docs/release/artifacts/aoe2war_factory_data_stage_v1.py': '96e9c5a693e55ba5475a44eba15aef3db9fd5d2b5fb2f296b7ca3eb89656c87d',
    'docs/release/artifacts/aoe2war_prepare_product_manifest_v2.py': '063e944565cf5ce8033844aef869dc90f3b64b75ceb975ca86ec9c9dbe6e1051',
    'docs/release/artifacts/aoe2war_product_release_controller_v3.py': 'fb31b5a8d9a95f67502f894bb88e27113d333c0f7da955c4e930cb7e0eaa748f',
    'scripts/aoe2_product_release.py': '59bb422dc3efaf5987dcda75b2dd48cfc7ae682adef5317a8f67f4a221d9c0ab',
    'tests/test_factory_data_publisher_v1.py': '1d9a1fd9bcf3ab475ea3439eec565abb382980254c5df6e19e645468e29494b4',
    'tests/test_factory_data_stage_v1.py': '14f54b6128946cb5322aaecdd66c0f599c9e1d189b5b4cba48570e62866529f9',
    'tests/test_product_release.py': '9c319843a47d27abdc616ccef80ec2692eb2b5d5a43d3ca034030cea83401306',
    'tests/test_product_release_recovery.py': 'f926c8b2ed37151525ac7f17742ded5b6d68f8c8b241cb837b19e33f2810ae3e',
    'tests/test_product_controller_recovery.py': '4ea4c27a7930e4d39b31f0c4c3da3df368c71812cdfbe170fc2f1845592e5594',
 }
# WE1's ten genuinely rereviewed documents, integrated from the exact
# stacked #1488 review head c7daa1a9. Only these exact bytes are admitted.
# Generated DocsV2 registry/index are checked by ORIGINAL docs_v2_check.py
# rather than hardcoding their hashes here (which would circularly invalidate
# their non-document implementation baseline on every policy change).
EXACT_WE2_FACTORY_DATA_DOC_PINS={
    'docs/OPERATOR_START_HERE.md': '7465afac5c438dd6b352f3c3efa727ec8db558fedcebfb2fd7c5e4215ed4faf5',
    'docs/PLAYER_IDENTITY_DISCOVERY_WAVE2.md': '667f2b74aa2053401c8e6614c2e5c8560754916d63b10ec5ec607cfc0e5fac60',
    'docs/SESSION_A_R25_BETS_PUBLIC_HISTORY_READMODEL_20261107.md': 'a702055899cfdc116ff481dbe5873673bb56efba051722f16a4064c487ffd966',
    'docs/SESSION_A_R25_PUBLIC_NONFINANCIAL_RECOVERY_V5U_20261107.md': 'dc0c803be3fa81476025e4c6a89ca4145077e90b49a8e1d06d484ccc04804b35',
    'docs/SESSION_A_R25_STEAM_V5V_PROTECTHOME_REPAIR_20261107.md': '011ced68aa01caffb6f70a2dd4711caf7561029b398c7f3b0cb1384402839be1',
    'docs/SESSION_B_R25_STEAM_REFRESH_RESTART_REVIEW.md': '19cf19684bf156db8f123a3fd7a92c51f8b4535857668d88d6563686a9b69be7',
    'docs/SESSION_B_R25_STEAM_V5T_EXPIRY_RACE_REVIEW.md': '226126ab408094a1f46bbb50982d2d4d07da20783e54428c371b80c58986938a',
    'docs/STAKING_TREASURY_PAYOUTS.md': 'ee7ea6dc4d2ed7b4e4a30fcf40e5a6adad6664028d7fc4038f68816ddc0a9b23',
    'docs/WARGRAPH_V1.md': '31d6f0acc7fadfd46dc784fb0bc786723bd7e820047603a107b999bd1be9cee6',
    'docs/WATCHER_NATIVE_STREAM_HANDOFF.md': 'ca0a26ebe1c97d2f1a12694c3a3af599fb0ccb3c3b1f2568702d9aecf7bc3bae',
 }
EXACT_WE2_FACTORY_DATA_DOC_GENERATED=frozenset({
    "docs/DOCUMENTATION_CONTROL_PLANE.md",
    "docs/document-registry.json",
})
EXACT_WE2_FACTORY_DATA_CHANGED=(frozenset(EXACT_WE2_FACTORY_DATA_PINS)
    |frozenset(EXACT_WE2_FACTORY_DATA_DOC_PINS)
    |EXACT_WE2_FACTORY_DATA_DOC_GENERATED)|{
    "scripts/product_boundary_guard.py",
    "tests/test_product_boundary_guard.py",
}

# WE2 post-T10 Factory V3 invocation-only repair. Historical DATA-stage SHA
# pins remain immutable. This admits exactly the new reviewed source + tests
# from canonical main without authorizing a WEBSITE permit or T7-T10 replay.
EXACT_WE2_FACTORY_V3_RECEIPT_BRANCH = "we2/factory-v3-invocation-reconciliation-20261124"
EXACT_WE2_FACTORY_V3_RECEIPT_BASE = "f14bf4625ed124beafe80dc34188dcb7da16daa0"
EXACT_WE2_FACTORY_V3_RECEIPT_PINS = {
    "scripts/aoe2_product_release.py":
        "5f261cd84bf54a05e6d462d368708e143b816a8f0abad47def41ccf4841bd454",
    "tests/test_product_deployment_invocation.py":
        "d888e194153f48a5fa7daf05acba89c23d40a1dc43ca9d8fde255a80b219d99a",
}
EXACT_WE2_FACTORY_V3_REVIEWED_DOC_PINS = {
    'docs/R25_B3_OPERATOR_EVIDENCE_RELEASE.md': '72c4f17896d9ef6a99cb4ad12c7fa53f2c24bdad56db2567c38152c17a43e0c2',
    'docs/R25_B4_KINGDOM_GRAPH_RELEASE.md': 'a1d46cb0dfcccc452cedfe44fdab39bae55626942cccad11dab97b16c0324237',
    'docs/SESSION_B_AI_SYSTEM_PERSONA_STEAM_BADGE_TRUTH_20261108.md': 'a278607d713aab54426074ccdf7bb238f56751186d03cf8b20fb67a3f7371a54',
    'docs/SESSION_B_MANAGED_MEDIA_FALLBACK_CACHE_RECOVERY_20261108.md': '9a5be6f084ba809c5bf655cc72a7a2c602c22e7be7f31cdac6507c9df8c48148',
    'docs/SESSION_B_PENDING_WOLO_PUBLIC_PRESENTATION_TRUTH_20261108.md': 'f5fe36b2e669bd480f6f14b1d15b4a837b9d6d1c62001854640d84b42d0d28cb',
    'docs/SESSION_B_PRIVATE_PENDING_GIFT_PUBLIC_CONSENT_20261108.md': 'a3549f1952e1a6e08c372964b5e336d3d2c7f4d6fe309fcdf36c655573262f3b',
    'docs/SESSION_B_R25_PUBLIC_PHYSICAL_RELEASE_20261108.md': 'cc00d413e77741f658378c3cf18dcddaa3da601695690f6884b16254f999f18f',
    'docs/SESSION_B_R25_STEAM_POSTCUTOVER_REPAIR_20261108.md': '9578fec04e4689da8b963f7976e62150cffa12f205c1509ff191ac6cecb6011f',
    'docs/SESSION_B_RESTRICTED_PUBLIC_REPLAY_READMODEL_20261108.md': 'd00d4ba9128c653724aa99c2b20f3fc6302d489b0fb65ecd30400ec1613f6030',
    'docs/SESSION_B_STEAM_V8_EXACT_RUNTIME_RELEASE_20261108.md': '648a1808ed35b68a63e5141e1bfd6e98e1e45392ff85ab49b1100ea1b5bee018',
    'docs/SESSION_B_TRAFFIC_CANONICAL_SINGLE_CHART_CORRECTION_20261108.md': '5ef5dccd95f8354ac375a95fad31d18b71edc08b11845f12614a640aa2a6d36a',
    'docs/SESSION_B_TRAFFIC_CURRENT_OBSERVATION_PUBLIC_VIEW_20261108.md': 'a07901d5aa4ed54118afd5e74ed72d357b9da85b8398c2684e6cc7910f7454c1',
    'docs/SESSION_B_TRAFFIC_STEAM_V7_SINGLE_RUNTIME_RELEASE_20261108.md': 'e7cbd7bd5a4aeb775c6e2dd698d18d48b25395bdbf5f9e85c22be7a853393ae8',
}
EXACT_WE2_FACTORY_V3_RECEIPT_GENERATED = frozenset({
    "docs/DOCUMENTATION_CONTROL_PLANE.md", "docs/document-registry.json",
})
EXACT_WE2_FACTORY_V3_RECEIPT_CHANGED = (
    frozenset(EXACT_WE2_FACTORY_V3_RECEIPT_PINS) |
    frozenset(EXACT_WE2_FACTORY_V3_REVIEWED_DOC_PINS) |
    EXACT_WE2_FACTORY_V3_RECEIPT_GENERATED |
    {"scripts/product_boundary_guard.py", "tests/test_product_boundary_guard.py"}
)

# WE2 separately reviewed public V3 invocation projection. Retain historic
# exact DATA and ninth-root pins; this is source review only, never ROOT install.
EXACT_WE2_V3_PUBLIC_BRANCH = 'we2/factory-v3-public-publisher-source-20261124'
EXACT_WE2_V3_PUBLIC_BASE = 'd7797cf7e34b230031193c563e7505b3c2b55c64'
EXACT_WE2_V3_PUBLIC_PINS = {
    'docs/release/artifacts/aoe2war_factory_public_status_v2.py': 'e1ba18b10824a00b3d942d94b7748a2d66fc20d6b100b402130ea89552c050af',
    'scripts/aoe2_product_release.py': 'e34dda657b6a1d4ce06ce800e5eeb3ea06a5818b45f2e6dfe623b3f383480a90',
    'tests/test_factory_public_status_v2.py': '22c103c203f5604bce9ad73c60c147609fc7a8eaac90f04403af5de64fc249bd',
    'tests/test_product_factory_publication.py': 'a46a33d359795286eae3303847a2efd1631bc4e668db353a911e933cef958c3e',
    'scripts/release/we2_factory_v3_public_publisher_reconcile_20261124.py': 'a8ef33b00a6669d60ec1e332f784e1fd8f86faea8cd52b8756286b0d4b1ced55',
    'tests/test_we2_factory_v3_public_publisher_reconcile.py': 'aa08b72b83bfd04f4a17650dfc013821eb1571409eb4cc8836ae7635a2bdd675',
}
EXACT_WE2_V3_PUBLIC_GENERATED = frozenset({
    "docs/DOCUMENTATION_CONTROL_PLANE.md", "docs/document-registry.json"
})
EXACT_WE2_V3_PUBLIC_CHANGED = (
    frozenset(EXACT_WE2_V3_PUBLIC_PINS) | EXACT_WE2_V3_PUBLIC_GENERATED |
    {"scripts/product_boundary_guard.py", "tests/test_product_boundary_guard.py"}
)

# WE2 root-security source review: one branch/base with immutable candidate
# guard/proxy bytes. This is *not* a scripts/ or WE2 wildcard.
# WE1 independently reviewed *new* original Factory post-T10 retention source.
# This does NOT inherit the 2026-11-19 v3 exception, grants no retire/copy,
# and binds exact branch, base, bytes and the entire changed-file set.
EXACT_WE2_FACTORY_RETENTION_BRANCH = "we2/factory-post-t10-retention-20261122"
EXACT_WE2_FACTORY_RETENTION_BASE = "5ead114347294b345a34700dffdc456c2bcc86ba"
EXACT_WE2_FACTORY_RETENTION_PINS = {
    "scripts/aoe2_product_release.py":
        "db53626c6b42944c47bffd7c6a2474a4355d8f6f5a28775c98e4214e6b689015",
    "scripts/aoe2_factory_retention_post_t10.py":
        "81eeea068721bf751d11366b13d6c75f876bce72d3629e58cde6b3f31151ca12",
    "tests/test_factory_retention_post_t10.py":
        "723b42341d91ff63201c723b1f4f3f132efa9c864ac602414e31b4a11e652b11",
}
EXACT_WE2_FACTORY_RETENTION_CHANGED = frozenset(EXACT_WE2_FACTORY_RETENTION_PINS) | {
    "scripts/product_boundary_guard.py",
    "tests/test_product_boundary_guard.py",
    "docs/DOCUMENTATION_CONTROL_PLANE.md",
    "docs/document-registry.json",
}


EXACT_WE2_STORAGE_BRANCH = "we2/storage-protected-ingress-20261120"
EXACT_WE2_STORAGE_BASE = "815d66ef94900d29bb50b7241dc47927a4343955"
EXACT_WE2_STORAGE_PINS = {
    "scripts/r25_b_guard_production_v1.cjs":
      "8e066dbb57c935f18b9198a40290e5efa717b6f21c892fcc077400d986ff4930",
    "docs/release/artifacts/aoe2war_storage_visual_exact_ingress_v1.conf":
      "463d7b269418d28663171a7b91d923146ca807f955ba5e217e9dbc47eefeaf10",
    "docs/release/artifacts/aoe2war_storage_visual_web_store_v1.conf":
      "7ee7e39536841eff01bcf85eccb9d28edcf7411532e1a5e8952edabdc2cf5705",
    "tests/test_r25_production_node_guard.py":
      "034758434e1c51b2f1165bac9f4116317d332f8b139c48c48899c8a485c16b44",
    "tests/test_we2_storage_visual_exact_ingress.py":
      "7d4f5daa73cdd2e73e20b9745bd9c01cf59f2e2628f06aea453a59e0dbed18b3",
    "docs/release/WE2_STORAGE_VISUAL_PROTECTED_INGRESS_20261120.md":
      "a45ddc319b26ef5390f2d8a36eb8febac8d208c9f5df8022e321d980d0386b20",
}
EXACT_WE2_STORAGE_CHANGED = frozenset(EXACT_WE2_STORAGE_PINS) | {
    "scripts/product_boundary_guard.py",
    "tests/test_product_boundary_guard.py",
    # DocsV2 implementation index is a source-owned *documentation-only*
    # commit after the exact executable implementation baseline.
    "docs/DOCUMENTATION_CONTROL_PLANE.md",
    "docs/document-registry.json",
}
# New exact bridge dual-path review. Preserve the historical storage-source
# pins unchanged; no branch wildcard, arbitrary exec file or root authorization.
EXACT_WE2_BRIDGE_BRANCH = "we2/bridge-dual-path-20261121"
EXACT_WE2_BRIDGE_BASE = "1bb42c53ebd44bc22b07a3b64862d39f457fb529"
EXACT_WE2_BRIDGE_PINS = {
    "app/api/internal/aoe2war-os/bridge/route.ts":
        "ededff41f0a633d089bd92e1059c2569723f79c65b3dc52b7cb69bdfbe3de96f",
    "scripts/r25_b_guard_production_v1.cjs":
        "87308f4d23b78d275eadd7705269014f6a2bc4620f5977eece76e7f2efa939fa",
    "tests/private-storage-visual-bridge.test.mts":
        "482f56d5b31f50cc0869f617cb5b17b107fb288a5600b60d05cd68a5578e8602",
    "deploy/aoe2war-bridge-dual-path.nginx.inc":
        "1d0bf51aa269c7695c4f5cdc2a65219d707064aa058b270aa56b5604a988d19b",
    "tests/bridge-dual-ingress-contract.test.mts":
        "f76f9d898690ce8a46e4ac2b188bb260be05a0182f7e72f708fcfb8e94081b27",
}
EXACT_WE2_BRIDGE_CHANGED = frozenset(EXACT_WE2_BRIDGE_PINS) | {
    "scripts/product_boundary_guard.py", "tests/test_product_boundary_guard.py",
    "docs/DOCUMENTATION_CONTROL_PLANE.md", "docs/document-registry.json",
}
BRANCH = re.compile(r"^(?:session-c/[a-zA-Z0-9._/-]+|session-b/ember-november-polish-20261116|we2/factory-v3-incident-recovery-20261119|we2/storage-protected-ingress-20261120|we2/bridge-dual-path-20261121|we2/factory-post-t10-retention-20261122|we2/factory-data-transport-20261123|we2/factory-v3-invocation-reconciliation-20261124|we2/factory-v3-public-publisher-source-20261124|we2/chat1513-exact-policy-successor-20261126|we3/chat1515-legacy-mutation-gate-20261127|fix/chat1518-persistent-read-ack-20261127|main)$")
REPO = re.compile(r"^Emaren/(?:app-prodn|kingdom-traders)$")
SAFE_COMPONENT = re.compile(r"^[A-Za-z0-9._+-]+$")


class BoundaryHold(ValueError):
    pass


def relative_path(raw: str) -> PurePosixPath:
    if not isinstance(raw, str) or not raw or "\x00" in raw:
        raise BoundaryHold("EMPTY_OR_NUL_PATH")
    if raw.startswith(("/", "~", "\\", "$")) or re.match(r"^[a-zA-Z]:", raw):
        raise BoundaryHold("ABSOLUTE_OR_EXPANDING_PATH")
    if "\\" in raw or "//" in raw:
        raise BoundaryHold("NONCANONICAL_SEPARATOR")
    pieces = raw.split("/")
    if any(x in {"", ".", ".."} or not SAFE_COMPONENT.fullmatch(x) for x in pieces):
        raise BoundaryHold("TRAVERSAL_OR_UNSAFE_COMPONENT")
    if any(x == ".git" for x in pieces):
        raise BoundaryHold("GIT_METADATA_FORBIDDEN")
    return PurePosixPath(raw)


def authorize_source(raw: str) -> str:
    path = relative_path(raw)
    parts = tuple(x.lower() for x in path.parts)
    if any(x in DENIED_DIRS or x in DENIED_NAMES for x in parts):
        raise BoundaryHold("PROTECTED_SOURCE_NAMESPACE")
    if any(x in str(path).lower() for x in DENIED_TEXT):
        raise BoundaryHold("PROTECTED_NATIVE_OR_EXEC_SURFACE")
    if path.suffix.lower() in DENIED_SUFFIXES:
        raise BoundaryHold("PROTECTED_FILE_TYPE")
    if parts[0] in {"scripts", ".github"} and str(path) not in APPROVED_SOURCE:
        # General nonfinancial tests are allowed, but scripts/workflows are
        # restricted execution surfaces requiring a separate reviewed change.
        raise BoundaryHold("UNREVIEWED_EXECUTABLE_SURFACE")
    return str(path)


def exact_we2_storage_blob(checkout: Path, raw: str) -> str:
    """One immutable reviewed file, held to base/branch/source elsewhere."""
    expected = EXACT_WE2_STORAGE_PINS.get(raw)
    if expected is None:
        raise BoundaryHold("WE2_STORAGE_UNPINNED_FILE")
    path = checkout
    for component in relative_path(raw).parts:
        path = path / component
        if path.is_symlink():
            raise BoundaryHold("WE2_STORAGE_SYMLINK_ANCESTOR")
    st = path.lstat()
    if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or
        st.st_uid != os.geteuid() or not 1 <= st.st_size <= 100_000 or
        stat.S_IMODE(st.st_mode) & 0o022):
        raise BoundaryHold("WE2_STORAGE_SINGLE_REGULAR_FILE")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        live = os.fstat(fd)
        if (live.st_dev, live.st_ino, live.st_size, live.st_mtime_ns) != (
            st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns):
            raise BoundaryHold("WE2_STORAGE_FILE_CHANGED")
        blob = os.read(fd, 100001)
    finally:
        os.close(fd)
    if len(blob) != st.st_size or hashlib.sha256(blob).hexdigest() != expected:
        raise BoundaryHold("WE2_STORAGE_EXACT_SHA_MISMATCH")
    return raw


def exact_we2_bridge_blob(checkout: Path, raw: str) -> str:
    expected = EXACT_WE2_BRIDGE_PINS.get(raw)
    if expected is None:
        raise BoundaryHold("WE2_BRIDGE_UNPINNED_FILE")
    path = checkout
    for part in relative_path(raw).parts:
        path = path / part
        if path.is_symlink():
            raise BoundaryHold("WE2_BRIDGE_SYMLINK_ANCESTOR")
    st = path.lstat()
    if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1
            or st.st_uid != os.geteuid() or not 1 <= st.st_size <= 100_000
            or stat.S_IMODE(st.st_mode) & 0o022):
        raise BoundaryHold("WE2_BRIDGE_SOURCE_CUSTODY")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        actual = os.fstat(fd)
        if (actual.st_dev, actual.st_ino, actual.st_size, actual.st_mtime_ns) != (
                st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns):
            raise BoundaryHold("WE2_BRIDGE_SOURCE_CHANGED")
        blob = os.read(fd, 100001)
    finally:
        os.close(fd)
    if len(blob) != st.st_size or hashlib.sha256(blob).hexdigest() != expected:
        raise BoundaryHold("WE2_BRIDGE_EXACT_SHA_MISMATCH")
    return raw


def authorize_changed_source(checkout: Path, base: str, raw: str) -> str:
    """No dynamic-route wildcard: admit one independently reviewable route."""
    if raw == "scripts/scan_os.py":
        if os.environ.get("BOUNDARY_BRANCH") != EXACT_C_SCAN_OS_BRANCH:
            raise BoundaryHold("C_SCAN_WRONG_BRANCH")
        if base != EXACT_C_SCAN_OS_BASE:
            raise BoundaryHold("C_SCAN_WRONG_BASE")
        _exact_c_scan_source_blob(checkout, raw)
        return raw
    if raw == EXACT_C_PRISMA_DOC_PATH:
        if os.environ.get("BOUNDARY_BRANCH") != EXACT_C_PRISMA_DOC_BRANCH:
            raise BoundaryHold("C_PRISMA_WRONG_BRANCH")
        if base != EXACT_C_PRISMA_DOC_BASE:
            raise BoundaryHold("C_PRISMA_WRONG_BASE")
        _exact_c_prisma_source_blob(checkout, raw, EXACT_C_PRISMA_DOC_SHA256)
        return raw
    if raw == EXACT_REVIEWED_KINGDOM_MENU_SCRIPT:
        if os.environ.get("BOUNDARY_BRANCH") != EXACT_REVIEWED_KINGDOM_MENU_BRANCH:
            raise BoundaryHold("KINGDOM_MENU_REVIEWED_WRONG_BRANCH")
        if base != EXACT_REVIEWED_KINGDOM_MENU_BASE:
            raise BoundaryHold("KINGDOM_MENU_REVIEWED_WRONG_BASE")
        if (checkout / "scripts").is_symlink():
            raise BoundaryHold("KINGDOM_MENU_REVIEWED_SYMLINK_ANCESTOR")
        path = checkout / relative_path(raw)
        st = path.lstat()
        if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or
            st.st_uid != os.geteuid() or not 1 <= st.st_size <= 25000 or
            stat.S_IMODE(st.st_mode) & 0o022):
            raise BoundaryHold("KINGDOM_MENU_REVIEWED_SINGLE_FILE")
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            live = os.fstat(fd)
            if (live.st_dev, live.st_ino, live.st_size) != (
                st.st_dev, st.st_ino, st.st_size):
                raise BoundaryHold("KINGDOM_MENU_REVIEWED_INODE_CHANGED")
            blob = os.read(fd, 25001)
        finally:
            os.close(fd)
        if (len(blob) != st.st_size or
            hashlib.sha256(blob).hexdigest() != EXACT_REVIEWED_KINGDOM_MENU_SHA256):
            raise BoundaryHold("KINGDOM_MENU_REVIEWED_EXACT_SHA_MISMATCH")
        return raw
    if (base == EXACT_WE2_BRIDGE_BASE
            and os.environ.get("BOUNDARY_BRANCH") == EXACT_WE2_BRIDGE_BRANCH
            and raw in EXACT_WE2_BRIDGE_PINS):
        return exact_we2_bridge_blob(checkout, raw)
    if raw == EXACT_REVIEWED_B_EMBER_GUARD and base == EXACT_WE2_STORAGE_BASE:
        if os.environ.get("BOUNDARY_BRANCH") != EXACT_WE2_STORAGE_BRANCH:
            raise BoundaryHold("WE2_STORAGE_WRONG_BRANCH")
        return exact_we2_storage_blob(checkout, raw)
    if raw == EXACT_REVIEWED_B_EMBER_GUARD:
        if base != EXACT_REVIEWED_B_EMBER_BASE:
            raise BoundaryHold("B_EMBER_GUARD_WRONG_BASE")
        path = checkout / "scripts" / "r25_b_guard_production_v1.cjs"
        if (checkout / "scripts").is_symlink():
            raise BoundaryHold("B_EMBER_GUARD_SYMLINK_ANCESTOR")
        st = path.lstat()
        if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1
                or st.st_uid != os.geteuid() or
                not 1 <= st.st_size <= 25000 or stat.S_IMODE(st.st_mode) & 0o022):
            raise BoundaryHold("B_EMBER_GUARD_SINGLE_REGULAR_FILE")
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            live = os.fstat(fd)
            if (live.st_dev, live.st_ino, live.st_size) != (st.st_dev, st.st_ino, st.st_size):
                raise BoundaryHold("B_EMBER_GUARD_INODE_CHANGED")
            blob = os.read(fd, 25001)
        finally:
            os.close(fd)
        if len(blob) != st.st_size or hashlib.sha256(blob).hexdigest() != EXACT_REVIEWED_B_EMBER_SHA256:
            raise BoundaryHold("B_EMBER_GUARD_EXACT_SHA_MISMATCH")
        return raw
    if raw == EXACT_REVIEWED_DYNAMIC_ROUTE:
        if base != EXACT_REVIEWED_DYNAMIC_BASE:
            raise BoundaryHold("REVIEWED_DYNAMIC_ROUTE_WRONG_BASE")
        # Bound every component by this literal constant; never resolve a
        # caller-provided path with arbitrary bracket or traversal segments.
        parent = checkout
        for part in ("app", "api", "media-assets", "[kind]", "[target]"):
            parent = parent / part
            if parent.is_symlink():
                raise BoundaryHold("REVIEWED_DYNAMIC_ROUTE_SYMLINK_ANCESTOR")
        path = parent / "route.ts"
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size <= 0 or st.st_size > 2_000_000:
            raise BoundaryHold("REVIEWED_DYNAMIC_ROUTE_REGULAR_FILE_REQUIRED")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(path, flags)
        try:
            live = os.fstat(descriptor)
            if (live.st_dev, live.st_ino, live.st_size) != (st.st_dev, st.st_ino, st.st_size):
                raise BoundaryHold("REVIEWED_DYNAMIC_ROUTE_INODE_CHANGED")
            content = os.read(descriptor, 2_000_001)
        finally:
            os.close(descriptor)
        if len(content) != st.st_size or hashlib.sha256(content).hexdigest() != EXACT_REVIEWED_DYNAMIC_SHA256:
            raise BoundaryHold("REVIEWED_DYNAMIC_ROUTE_EXACT_SHA_MISMATCH")
        return raw
    if raw == EXACT_REVIEWED_B_BROWSER_SCRIPT:
        if base != EXACT_REVIEWED_B_BROWSER_BASE:
            raise BoundaryHold("B_BROWSER_REVIEWED_WRONG_BASE")
        relative = relative_path(raw)
        path = checkout / relative
        if (checkout / "scripts").is_symlink():
            raise BoundaryHold("B_BROWSER_SYMLINK_ANCESTOR")
        st = path.lstat()
        if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1
                or st.st_uid != os.geteuid() or not 1 <= st.st_size <= 100000):
            raise BoundaryHold("B_BROWSER_SINGLE_REGULAR_FILE_REQUIRED")
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            live = os.fstat(descriptor)
            if (live.st_dev, live.st_ino, live.st_size) != (st.st_dev, st.st_ino, st.st_size):
                raise BoundaryHold("B_BROWSER_INODE_CHANGED")
            content = os.read(descriptor, 100001)
        finally:
            os.close(descriptor)
        if (len(content) != st.st_size or
                hashlib.sha256(content).hexdigest() != EXACT_REVIEWED_B_BROWSER_SHA256):
            raise BoundaryHold("B_BROWSER_EXACT_SHA_MISMATCH")
        return raw
    # Dedicated exact DATA-stage source exception: never reuse legacy
    # original Factory or retention review pins for this new protected blob.
    if (base == EXACT_WE2_FACTORY_DATA_BASE and
            os.environ.get("BOUNDARY_BRANCH") == EXACT_WE2_FACTORY_DATA_BRANCH and
            raw in EXACT_WE2_FACTORY_DATA_PINS):
        return exact_we2_factory_data_blob(checkout,raw)
    # Original DATA Factory source remains frozen. Post-T10 V3 receipt
    # code is a separately qualified exact branch/base/hash transition.
    if (base == EXACT_WE2_FACTORY_V3_RECEIPT_BASE and
            os.environ.get("BOUNDARY_BRANCH") == EXACT_WE2_FACTORY_V3_RECEIPT_BRANCH and
            raw in EXACT_WE2_FACTORY_V3_RECEIPT_PINS):
        return exact_we2_factory_v3_receipt_blob(checkout, raw)
    # Separate frozen-root public publisher V3 projection source admission.
    if (base == EXACT_WE2_V3_PUBLIC_BASE and
        os.environ.get("BOUNDARY_BRANCH") == EXACT_WE2_V3_PUBLIC_BRANCH and
        raw in EXACT_WE2_V3_PUBLIC_PINS):
        return exact_we2_v3_public_blob(checkout, raw)
    # New exact post-T10 source review, distinct from the frozen v3 runner.
    if (base == EXACT_WE2_FACTORY_RETENTION_BASE and
            os.environ.get("BOUNDARY_BRANCH") == EXACT_WE2_FACTORY_RETENTION_BRANCH
            and raw in EXACT_WE2_FACTORY_RETENTION_PINS):
        return exact_we2_factory_retention_blob(checkout, raw)
    # One exact reviewed Factory-root pin transition on the sole WE2 branch.
    # This does not admit a general release runner or change root authority.
    if raw == "scripts/aoe2_product_release.py" and base == EXACT_WE2_FACTORY_BASE:
        if os.environ.get("BOUNDARY_BRANCH") != EXACT_WE2_FACTORY_BRANCH:
            raise BoundaryHold("WE2_FACTORY_RUNNER_BRANCH")
        target=checkout/"scripts/aoe2_product_release.py"
        st=target.lstat()
        if (target.is_symlink() or (checkout/"scripts").is_symlink()
            or not stat.S_ISREG(st.st_mode) or st.st_nlink!=1
            or st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)&0o022
            or not 100<=st.st_size<=100000):
            raise BoundaryHold("WE2_FACTORY_RUNNER_CUSTODY")
        fd=os.open(target,os.O_RDONLY|os.O_NOFOLLOW)
        try:
            live=os.fstat(fd)
            if (live.st_dev,live.st_ino,live.st_size)!=(st.st_dev,st.st_ino,st.st_size):
                raise BoundaryHold("WE2_FACTORY_RUNNER_INODE")
            raw_bytes=os.read(fd,100001)
        finally:
            os.close(fd)
        if len(raw_bytes)!=st.st_size or hashlib.sha256(raw_bytes).hexdigest()!=EXACT_WE2_FACTORY_SHA256["scripts/aoe2_product_release.py"]:
            raise BoundaryHold("WE2_FACTORY_RUNNER_SHA256")
        return raw
    if (raw in EXACT_REVIEWED_DEPLOYMENT_OS_SOURCE or
            raw in EXACT_REVIEWED_DEPLOYMENT_OS_F1_SOURCE):
        if base == EXACT_REVIEWED_DEPLOYMENT_OS_BASE:
            pinned = EXACT_REVIEWED_DEPLOYMENT_OS_SOURCE
        elif base == EXACT_REVIEWED_DEPLOYMENT_OS_F1_BASE:
            pinned = EXACT_REVIEWED_DEPLOYMENT_OS_F1_SOURCE
        else:
            raise BoundaryHold("DEPLOYMENT_OS_REVIEWED_WRONG_BASE")
        if raw not in pinned:
            raise BoundaryHold("DEPLOYMENT_OS_UNREVIEWED_FOR_BASE")
        relative = relative_path(raw)
        path = checkout / relative
        parent = checkout
        for part in relative.parts[:-1]:
            parent = parent / part
            if parent.is_symlink():
                raise BoundaryHold("DEPLOYMENT_OS_SYMLINK_ANCESTOR")
        st = path.lstat()
        if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1
                or st.st_uid != os.geteuid() or st.st_size <= 0
                or st.st_size > 100000):
            raise BoundaryHold("DEPLOYMENT_OS_SINGLE_REGULAR_FILE_REQUIRED")
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            live = os.fstat(descriptor)
            if ((live.st_dev, live.st_ino, live.st_size)
                    != (st.st_dev, st.st_ino, st.st_size)):
                raise BoundaryHold("DEPLOYMENT_OS_INODE_CHANGED")
            content = os.read(descriptor, 100001)
        finally:
            os.close(descriptor)
        if (len(content) != st.st_size or hashlib.sha256(content).hexdigest()
                != pinned[raw]):
            raise BoundaryHold("DEPLOYMENT_OS_EXACT_SHA_MISMATCH")
        return raw
    relative = relative_path(raw)
    name = str(relative)
    if name != EXACT_REVIEWED_SCRIPT:
        return authorize_source(name)
    if base == EXACT_REVIEWED_BASE:
        expected_sha = EXACT_REVIEWED_SHA256
    elif base == EXACT_REVIEWED_FACTORY_BASE:
        expected_sha = EXACT_REVIEWED_FACTORY_SHA256
    else:
        raise BoundaryHold("REVIEWED_EXECUTABLE_WRONG_BASE")
    path = checkout / relative
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size < 1 or st.st_size > 500_000:
        raise BoundaryHold("REVIEWED_EXECUTABLE_NOT_SINGLE_REGULAR_FILE")
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        live = os.fstat(descriptor)
        if (live.st_dev, live.st_ino, live.st_size) != (st.st_dev, st.st_ino, st.st_size):
            raise BoundaryHold("REVIEWED_EXECUTABLE_CHANGED_INODE")
        content = os.read(descriptor, 500_001)
    finally:
        os.close(descriptor)
    if len(content) != st.st_size or hashlib.sha256(content).hexdigest() != expected_sha:
        raise BoundaryHold("REVIEWED_EXECUTABLE_EXACT_SHA_MISMATCH")
    return name


def authorize_output(raw: str, checkout: Path, product_root: Path) -> Path:
    relative = relative_path(raw)
    value = str(relative)
    if not any(value.startswith(prefix) for prefix in OUTPUT_PREFIXES):
        raise BoundaryHold("UNAPPROVED_ARTIFACT_DESTINATION")
    checkout = checkout.resolve(strict=True)
    product_root = product_root.resolve(strict=True)
    if not checkout.is_relative_to(product_root):
        raise BoundaryHold("CHECKOUT_OUTSIDE_PRODUCT")
    candidate = checkout
    for part in relative.parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise BoundaryHold("SYMLINK_DESTINATION")
        # Paths must not redirect to another filesystem, including bind mounts.
        if candidate.exists() and candidate.stat().st_dev != checkout.stat().st_dev:
            raise BoundaryHold("MOUNT_ESCAPE")
    if not candidate.resolve(strict=False).is_relative_to(checkout):
        raise BoundaryHold("DESTINATION_ESCAPE")
    return candidate


def authorize_task(payload: dict) -> tuple[str, ...]:
    if not isinstance(payload, dict) or set(payload) != {"argv", "cwd", "output"}:
        raise BoundaryHold("UNREVIEWED_TASK_FIELDS")
    argv = payload["argv"]
    if not isinstance(argv, list) or any(not isinstance(s, str) for s in argv):
        raise BoundaryHold("TASK_ARGV_REQUIRED")
    if tuple(argv) not in ALLOWED_TASK_ARGV:
        raise BoundaryHold("UNAUTHORIZED_COMMAND")
    if payload["cwd"] != "." or payload["output"] is not None:
        raise BoundaryHold("TASK_CWD_OR_OUTPUT_NOT_APPROVED")
    return tuple(argv)


def validate_git_pointer(checkout: Path, product_root: Path, repo_name: str) -> None:
    marker = checkout / ".git"
    if marker.is_symlink():
        raise BoundaryHold("SYMLINK_GIT_MARKER")
    if marker.is_dir():
        if marker.resolve(strict=True) != checkout.resolve(strict=True) / ".git":
            raise BoundaryHold("GIT_DIRECTORY_ESCAPE")
        return
    if not marker.is_file():
        raise BoundaryHold("MISSING_GIT_MARKER")
    data = marker.read_text(encoding="utf-8")
    if len(data) > 512 or not data.startswith("gitdir: ") or len(data.splitlines()) != 1:
        raise BoundaryHold("INVALID_GIT_POINTER")
    pointer = data.removeprefix("gitdir: ").strip()
    p = Path(pointer)
    if not p.is_absolute() or ".." in p.parts or p.is_symlink():
        raise BoundaryHold("UNSAFE_GIT_POINTER")
    try:
        actual = p.resolve(strict=True)
    except OSError as exc:
        raise BoundaryHold("UNRESOLVED_GIT_POINTER") from exc
    expected_bases = (
        product_root / ("app-prodn" if repo_name.endswith("app-prodn") else "kingdom-traders") / ".git" / "worktrees",
        product_root / "session-b-app-c02" / ".git" / "worktrees",
    )
    if not any(actual.is_relative_to(b.resolve(strict=False)) for b in expected_bases):
        raise BoundaryHold("GIT_POINTER_OUTSIDE_APPROVED_PRODUCT_ADMIN")
    if actual.stat().st_uid != checkout.stat().st_uid:
        raise BoundaryHold("GIT_POINTER_OWNER_MISMATCH")


def git(checkout: Path, *args: str) -> str:
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
    result = subprocess.run(["git", "-C", str(checkout), *args],
                            capture_output=True, text=True, timeout=25, env=env,
                            check=False)
    if result.returncode:
        raise BoundaryHold("GIT_COMMAND_FAILED:" + args[0])
    return result.stdout.strip()


def check_checkout(checkout: Path, repo_name: str, expected_sha: str,
                   expected_branch: str, product_root: Path,
                   *, ci: bool) -> dict:
    if not REPO.fullmatch(repo_name) or not SHA.fullmatch(expected_sha):
        raise BoundaryHold("BAD_PIN_OR_REPO")
    if not BRANCH.fullmatch(expected_branch) or "//" in expected_branch or ".." in expected_branch:
        raise BoundaryHold("BAD_BRANCH")
    if ci:
        if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("GITHUB_REPOSITORY") != repo_name:
            raise BoundaryHold("UNTRUSTED_CI_IDENTITY")
        if checkout.resolve(strict=True) != Path(os.environ.get("GITHUB_WORKSPACE", "/nonexistent")).resolve(strict=True):
            raise BoundaryHold("CI_CHECKOUT_MISMATCH")
    else:
        if not checkout.resolve(strict=True).is_relative_to(product_root.resolve(strict=True)):
            raise BoundaryHold("CHECKOUT_OUTSIDE_PRODUCT")
        if checkout.stat().st_uid != os.geteuid():
            raise BoundaryHold("SOURCE_OWNER_MISMATCH")
    if checkout.is_symlink() or checkout.stat().st_uid != (checkout / ".git").stat().st_uid:
        raise BoundaryHold("CHECKOUT_OWNER_OR_LINK_MISMATCH")
    validate_git_pointer(checkout, product_root, repo_name) if not ci else None
    if Path(git(checkout, "rev-parse", "--show-toplevel")).resolve(strict=True) != checkout.resolve(strict=True):
        raise BoundaryHold("WORKTREE_ROOT_MISMATCH")
    origin = git(checkout, "remote", "get-url", "origin")
    if origin not in ORIGINS[repo_name]:
        raise BoundaryHold("REMOTE_ORIGIN_MISMATCH")
    if git(checkout, "rev-parse", "HEAD") != expected_sha:
        raise BoundaryHold("SOURCE_SHA_MISMATCH")
    if not ci and git(checkout, "branch", "--show-current") != expected_branch:
        raise BoundaryHold("SOURCE_BRANCH_MISMATCH")
    if git(checkout, "status", "--porcelain=v1", "--untracked-files=normal"):
        raise BoundaryHold("DIRTY_SOURCE")
    return {"repo": repo_name, "sha": expected_sha, "branch": expected_branch, "origin": origin}


# B-owned source-only admission for the exact WE1-reviewed Watcher SQL pair.
# No change to general SQL denial, task argv, financial or DB write authority.
EXACT_B_WATCHER_BASE = "a187ada489ce76c939d6d52218ee5a7f22520921"
EXACT_B_WATCHER_BRANCH = "session-c/we3-watcher-v3-release-20261124"
EXACT_B_WATCHER_REVIEWED = "c5577d3050631a2426ea66816dc6b18c0a9ddd84"
EXACT_B_WATCHER_SQL = {
    "config/nonfinancial-public-watcher-v3.sql":
        (13699, "b46f4eb2804cb49a8fdc807e7d0a6f80b49c6bce023581acf7568120ef55c820"),
    "tests/fixtures/current-watcher-v3-original.sql":
        (12687, "d97dc6cc41cd33a86f5a8e0529593ae99b905535cf626f4775b5be4264d1236d"),
}
# Exact WE3 legacy regression correction; this is not another SQL admission.
EXACT_B_WATCHER_REGRESSION = "tests/test_r25_public_watcher_source_parity.py"
EXACT_B_WATCHER_REGRESSION_SHA256 = "d47078b09e710ee7b36354c71d1cef46c4febcac63fc8a67dd0b758e58629c84"
EXACT_B_WATCHER_CHANGED = frozenset(EXACT_B_WATCHER_SQL) | {
    EXACT_B_WATCHER_REGRESSION,
    "lib/currentWatcherAccountState.ts",
    "lib/currentWatcherAccountStateRefreshGate.ts",
    "tests/current-watcher-v3-refresh-retry.test.mts",
    "tests/replay-projection-cache-v2.test.mts",
    "tests/test_current_watcher_v3_sql_pg.py",
    "scripts/product_boundary_guard.py",
    "tests/test_product_boundary_guard.py",
    "docs/DOCUMENTATION_CONTROL_PLANE.md",
    "docs/document-registry.json",
}


def exact_b_watcher_blob(checkout: Path, raw: str) -> str:
    if raw not in EXACT_B_WATCHER_SQL:
        raise BoundaryHold("B_WATCHER_UNREVIEWED_SQL")
    size, digest = EXACT_B_WATCHER_SQL[raw]
    target = checkout
    for part in relative_path(raw).parts:
        target = target / part
        if target.is_symlink():
            raise BoundaryHold("B_WATCHER_SYMLINK")
    st = target.lstat()
    if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1
            or st.st_uid != os.geteuid() or st.st_size != size
            or stat.S_IMODE(st.st_mode) & 0o022):
        raise BoundaryHold("B_WATCHER_SOURCE_CUSTODY")
    identity = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns,
                          x.st_ctime_ns, x.st_uid, x.st_mode, x.st_nlink)
    fd = os.open(target, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if identity(os.fstat(fd)) != identity(st):
            raise BoundaryHold("B_WATCHER_SOURCE_RACE")
        data = os.read(fd, size + 1)
        if identity(os.fstat(fd)) != identity(st):
            raise BoundaryHold("B_WATCHER_SOURCE_RACE")
    finally:
        os.close(fd)
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise BoundaryHold("B_WATCHER_SQL_SHA")
    return raw


def check_exact_b_watcher_context(checkout: Path, repo: str, branch: str,
                                  base: str, sha: str, *, ci: bool) -> None:
    if repo != "Emaren/app-prodn" or base != EXACT_B_WATCHER_BASE:
        raise BoundaryHold("B_WATCHER_REPO_OR_BASE")
    if branch not in (EXACT_B_WATCHER_BRANCH, "main"):
        raise BoundaryHold("B_WATCHER_BRANCH")
    if ci:
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
        if branch == EXACT_B_WATCHER_BRANCH:
            pr = event.get("pull_request", {})
            h, b = pr.get("head", {}), pr.get("base", {})
            if (os.environ.get("GITHUB_EVENT_NAME") != "pull_request"
                    or event.get("number") != 1499
                    or (h.get("repo") or {}).get("full_name") != repo
                    or (b.get("repo") or {}).get("full_name") != repo
                    or h.get("ref") != branch or h.get("sha") != sha
                    or b.get("ref") != "main" or b.get("sha") != base):
                raise BoundaryHold("B_WATCHER_PR_IDENTITY")
        elif (os.environ.get("GITHUB_EVENT_NAME") != "push"
              or event.get("ref") != "refs/heads/main"
              or event.get("before") != base or event.get("after") != sha
              or (event.get("repository") or {}).get("full_name") != repo):
            raise BoundaryHold("B_WATCHER_MAIN_IDENTITY")
    if branch == "main":
        parents = git(checkout, "rev-list", "--parents", "-n", "1", sha).split()
        if len(parents) != 3 or parents[:2] != [sha, base]:
            raise BoundaryHold("B_WATCHER_MAIN_PARENTS")
        candidate = parents[2]
        if git(checkout, "rev-parse", sha + "^{tree}") != git(
                checkout, "rev-parse", candidate + "^{tree}"):
            raise BoundaryHold("B_WATCHER_MAIN_TREE")
    else:
        candidate = sha
    if git(checkout, "merge-base", EXACT_B_WATCHER_REVIEWED, candidate) != EXACT_B_WATCHER_REVIEWED:
        raise BoundaryHold("B_WATCHER_REVIEW_ANCESTRY")
    if git(checkout, "merge-base", base, candidate) != base:
        raise BoundaryHold("B_WATCHER_BASE_ANCESTRY")


def exact_b_watcher_changes(checkout: Path, base: str) -> list[str]:
    # Include deletions and type changes; do not inherit ordinary diff-filter.
    changes = git(checkout, "diff", "--name-status", "--no-renames", base, "HEAD", "--")
    rows = [line.split("\t") for line in changes.splitlines()]
    if (any(len(row) != 2 or row[0] not in ("A", "M") for row in rows)
            or len(rows) != len(EXACT_B_WATCHER_CHANGED)
            or {row[1] for row in rows} != EXACT_B_WATCHER_CHANGED):
        raise BoundaryHold("B_WATCHER_EXACT_CHANGED_SCOPE")
    for _, raw in rows:
        if raw in EXACT_B_WATCHER_SQL:
            exact_b_watcher_blob(checkout, raw)
        else:
            authorize_changed_source(checkout, base, raw)
        if raw == EXACT_B_WATCHER_REGRESSION:
            target = checkout
            for part in relative_path(raw).parts:
                target = target / part
                if target.is_symlink():
                    raise BoundaryHold("B_WATCHER_REGRESSION_SYMLINK")
            if hashlib.sha256(target.read_bytes()).hexdigest() != EXACT_B_WATCHER_REGRESSION_SHA256:
                raise BoundaryHold("B_WATCHER_REGRESSION_SHA")
        mode = git(checkout, "ls-files", "--stage", "--", raw)
        if not mode.startswith("100644 ") or len(mode.splitlines()) != 1:
            raise BoundaryHold("B_WATCHER_INDEX_MODE")
    return [row[1] for row in rows]


def changed_source(checkout: Path, base: str) -> list[str]:
    if not SHA.fullmatch(base):
        raise BoundaryHold("UNPINNED_BASE_SHA")
    names = git(checkout, "diff", "--name-only", "--diff-filter=ACMRTUXB",
                base, "HEAD", "--")
    changes = names.splitlines() if names else []
    for name in changes:
        authorize_changed_source(checkout, base, name)
        mode = git(checkout, "ls-files", "--stage", "--", name)
        if mode.startswith("120000 "):
            raise BoundaryHold("SYMLINK_SOURCE_CHANGE")
    return changes


def exact_we2_factory_data_blob(checkout: Path, raw: str) -> str:
    """Validate an exact reviewed DATA-stage blob via O_NOFOLLOW fd."""
    expected=EXACT_WE2_FACTORY_DATA_PINS.get(
        raw,EXACT_WE2_FACTORY_DATA_DOC_PINS.get(raw))
    if expected is None:
        raise BoundaryHold("WE2_FACTORY_DATA_UNPINNED_SOURCE")
    p=checkout
    for part in relative_path(raw).parts:
        p=p/part
        if p.is_symlink():
            raise BoundaryHold("WE2_FACTORY_DATA_SYMLINK")
    st=p.lstat()
    if (not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or
        st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)&0o022 or
        not 1<=st.st_size<=150000):
        raise BoundaryHold("WE2_FACTORY_DATA_SOURCE_CUSTODY")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        live=os.fstat(fd)
        if (live.st_dev,live.st_ino,live.st_size,live.st_mtime_ns)!=(
                st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns):
            raise BoundaryHold("WE2_FACTORY_DATA_INODE_CHANGED")
        content=os.read(fd,150001)
    finally:
        os.close(fd)
    if len(content)!=st.st_size or hashlib.sha256(content).hexdigest()!=expected:
        raise BoundaryHold("WE2_FACTORY_DATA_SOURCE_SHA")
    return raw

def exact_we2_factory_v3_receipt_blob(checkout: Path, raw: str) -> str:
    expected = EXACT_WE2_FACTORY_V3_RECEIPT_PINS.get(raw, EXACT_WE2_FACTORY_V3_REVIEWED_DOC_PINS.get(raw))
    if expected is None:
        raise BoundaryHold("WE2_V3_RECEIPT_UNPINNED")
    target = checkout
    for part in relative_path(raw).parts:
        target = target / part
        if target.is_symlink():
            raise BoundaryHold("WE2_V3_RECEIPT_SYMLINK")
    st = target.lstat()
    if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or
            st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) & 0o022 or
            not 1 <= st.st_size <= 150000):
        raise BoundaryHold("WE2_V3_RECEIPT_FILE_AUTHORITY")
    fd = os.open(target, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        observed = os.fstat(fd)
        if (observed.st_dev, observed.st_ino, observed.st_size,
                observed.st_mtime_ns) != (
                st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns):
            raise BoundaryHold("WE2_V3_RECEIPT_INODE_RACE")
        raw_bytes = os.read(fd, 150001)
    finally:
        os.close(fd)
    if (len(raw_bytes) != st.st_size or
            hashlib.sha256(raw_bytes).hexdigest() != expected):
        raise BoundaryHold("WE2_V3_RECEIPT_SHA")
    return raw


def check_exact_we2_factory_v3_receipt_source(checkout: Path, repo: str,
                                              branch: str, base: str,
                                              changes: list[str]) -> None:
    if branch != EXACT_WE2_FACTORY_V3_RECEIPT_BRANCH:
        return
    if repo != "Emaren/app-prodn" or base != EXACT_WE2_FACTORY_V3_RECEIPT_BASE:
        raise BoundaryHold("WE2_V3_RECEIPT_BASE_OR_REPO")
    if (len(changes) != len(EXACT_WE2_FACTORY_V3_RECEIPT_CHANGED) or
            frozenset(changes) != EXACT_WE2_FACTORY_V3_RECEIPT_CHANGED):
        raise BoundaryHold("WE2_V3_RECEIPT_CHANGED_SCOPE")
    for raw in EXACT_WE2_FACTORY_V3_RECEIPT_PINS:
        exact_we2_factory_v3_receipt_blob(checkout, raw)
    for raw in EXACT_WE2_FACTORY_V3_REVIEWED_DOC_PINS:
        exact_we2_factory_v3_receipt_blob(checkout, raw)


def exact_we2_v3_public_blob(checkout: Path, raw: str) -> str:
    expected = EXACT_WE2_V3_PUBLIC_PINS.get(raw)
    if expected is None:
        raise BoundaryHold("WE2_V3_PUBLIC_UNPINNED")
    path = checkout
    for part in relative_path(raw).parts:
        path = path / part
        if path.is_symlink():
            raise BoundaryHold("WE2_V3_PUBLIC_SYMLINK")
    st = path.lstat()
    if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or
            st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) & 0o022 or
            not 1 <= st.st_size <= 150000):
        raise BoundaryHold("WE2_V3_PUBLIC_FILE_AUTHORITY")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        live = os.fstat(fd)
        if ((live.st_dev,live.st_ino,live.st_size,live.st_mtime_ns) !=
            (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)):
            raise BoundaryHold("WE2_V3_PUBLIC_INODE_RACE")
        data = os.read(fd,150001)
    finally:
        os.close(fd)
    if len(data) != st.st_size or hashlib.sha256(data).hexdigest() != expected:
        raise BoundaryHold("WE2_V3_PUBLIC_SHA")
    return raw


def check_exact_we2_v3_public_source(checkout: Path, repo: str,
                                     branch: str, base: str,
                                     changes: list[str]) -> None:
    if branch != EXACT_WE2_V3_PUBLIC_BRANCH:
        return
    if repo != "Emaren/app-prodn" or base != EXACT_WE2_V3_PUBLIC_BASE:
        raise BoundaryHold("WE2_V3_PUBLIC_BASE_OR_REPO")
    if (len(changes)!=len(EXACT_WE2_V3_PUBLIC_CHANGED) or
            frozenset(changes)!=EXACT_WE2_V3_PUBLIC_CHANGED):
        raise BoundaryHold("WE2_V3_PUBLIC_CHANGED_SCOPE")
    for raw in EXACT_WE2_V3_PUBLIC_PINS:
        exact_we2_v3_public_blob(checkout, raw)


def check_exact_we2_factory_data_source(checkout: Path, repo: str, branch: str,
                                        base: str, changes: list[str]) -> None:
    if branch!=EXACT_WE2_FACTORY_DATA_BRANCH:
        return
    if repo!="Emaren/app-prodn" or base!=EXACT_WE2_FACTORY_DATA_BASE:
        raise BoundaryHold("WE2_FACTORY_DATA_REPO_OR_BASE")
    if (len(changes)!=len(EXACT_WE2_FACTORY_DATA_CHANGED) or
            frozenset(changes)!=EXACT_WE2_FACTORY_DATA_CHANGED):
        raise BoundaryHold("WE2_FACTORY_DATA_CHANGED_SCOPE")
    for file in EXACT_WE2_FACTORY_DATA_PINS:
        exact_we2_factory_data_blob(checkout,file)
    for file in EXACT_WE2_FACTORY_DATA_DOC_PINS:
        exact_we2_factory_data_blob(checkout,file)

def check_exact_we2_factory_source(checkout: Path, repo: str, branch: str,
                                  base: str, changes: list[str]) -> None:
    if branch != EXACT_WE2_FACTORY_BRANCH:
        return
    if repo != "Emaren/app-prodn" or base != EXACT_WE2_FACTORY_BASE:
        raise BoundaryHold("WE2_FACTORY_EXACT_BASE_OR_REPO")
    if frozenset(changes) != EXACT_WE2_FACTORY_CHANGED or len(changes) != len(EXACT_WE2_FACTORY_CHANGED):
        raise BoundaryHold("WE2_FACTORY_EXACT_SOURCE_SCOPE")
    for relative, expected in EXACT_WE2_FACTORY_SHA256.items():
        target=checkout
        for component in Path(relative).parts:
            target=target/component
            if target.is_symlink():
                raise BoundaryHold("WE2_FACTORY_SYMLINK_ANCESTOR")
        st=target.lstat()
        if (not stat.S_ISREG(st.st_mode) or st.st_nlink!=1
            or st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode)&0o022
            or not 100<=st.st_size<=100000):
            raise BoundaryHold("WE2_FACTORY_PROTECTED_SOURCE_CUSTODY")
        fd=os.open(target,os.O_RDONLY|os.O_NOFOLLOW)
        try:
            live=os.fstat(fd)
            if (live.st_dev,live.st_ino,live.st_size)!=(st.st_dev,st.st_ino,st.st_size):
                raise BoundaryHold("WE2_FACTORY_INODE_CHANGED")
            raw=os.read(fd,100001)
        finally:
            os.close(fd)
        if len(raw)!=st.st_size or hashlib.sha256(raw).hexdigest()!=expected:
            raise BoundaryHold("WE2_FACTORY_EXACT_SOURCE_SHA256_DRIFT")

def exact_we2_factory_retention_blob(checkout: Path, raw: str) -> str:
    expected = EXACT_WE2_FACTORY_RETENTION_PINS.get(raw)
    if expected is None:
        raise BoundaryHold("WE2_RETENTION_UNPINNED_SOURCE")
    target = checkout
    for part in relative_path(raw).parts:
        target = target / part
        if target.is_symlink():
            raise BoundaryHold("WE2_RETENTION_SOURCE_SYMLINK")
    st = target.lstat()
    if (not stat.S_ISREG(st.st_mode) or st.st_uid != os.geteuid()
            or st.st_nlink != 1 or stat.S_IMODE(st.st_mode) & 0o022
            or not 100 <= st.st_size <= 100000):
        raise BoundaryHold("WE2_RETENTION_SOURCE_CUSTODY")
    fd = os.open(target, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        live = os.fstat(fd)
        if (live.st_dev, live.st_ino, live.st_size, live.st_mtime_ns) != (
                st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns):
            raise BoundaryHold("WE2_RETENTION_SOURCE_INODE_CHANGED")
        data = os.read(fd, 100001)
    finally:
        os.close(fd)
    if len(data) != st.st_size or hashlib.sha256(data).hexdigest() != expected:
        raise BoundaryHold("WE2_RETENTION_SOURCE_HASH_DRIFT")
    return raw


def check_exact_we2_factory_retention_source(
        checkout: Path, repo: str, branch: str, base: str, changes: list[str]) -> None:
    if branch != EXACT_WE2_FACTORY_RETENTION_BRANCH:
        return
    if repo != "Emaren/app-prodn" or base != EXACT_WE2_FACTORY_RETENTION_BASE:
        raise BoundaryHold("WE2_RETENTION_SOURCE_REPO_OR_BASE")
    if (len(changes) != len(EXACT_WE2_FACTORY_RETENTION_CHANGED)
            or frozenset(changes) != EXACT_WE2_FACTORY_RETENTION_CHANGED):
        raise BoundaryHold("WE2_RETENTION_EXACT_CHANGED_PATHS")
    for path in EXACT_WE2_FACTORY_RETENTION_PINS:
        exact_we2_factory_retention_blob(checkout, path)


def check_exact_we2_storage_source(checkout: Path, repo: str, branch: str,
                                   base: str, changes: list[str]) -> None:
    """No blanket branch, arbitrary changed script or later source revision."""
    if branch != EXACT_WE2_STORAGE_BRANCH:
        return
    if repo != "Emaren/app-prodn" or base != EXACT_WE2_STORAGE_BASE:
        raise BoundaryHold("WE2_STORAGE_EXACT_BASE_OR_REPO")
    if len(changes) != len(EXACT_WE2_STORAGE_CHANGED) or (
        frozenset(changes) != EXACT_WE2_STORAGE_CHANGED):
        raise BoundaryHold("WE2_STORAGE_EXACT_CHANGED_SET")
    for name in EXACT_WE2_STORAGE_PINS:
        exact_we2_storage_blob(checkout, name)


def check_exact_we2_bridge_source(checkout: Path, repo: str, branch: str,
                                  base: str, changes: list[str]) -> None:
    if branch != EXACT_WE2_BRIDGE_BRANCH:
        return
    if repo != "Emaren/app-prodn" or base != EXACT_WE2_BRIDGE_BASE:
        raise BoundaryHold("WE2_BRIDGE_EXACT_BASE_OR_REPO")
    if len(changes) != len(EXACT_WE2_BRIDGE_CHANGED) or (
            frozenset(changes) != EXACT_WE2_BRIDGE_CHANGED):
        raise BoundaryHold("WE2_BRIDGE_EXACT_CHANGED_SET")
    for name in EXACT_WE2_BRIDGE_PINS:
        exact_we2_bridge_blob(checkout, name)


def _exact_c_prisma_source_blob(checkout: Path, relative: str, expected: str) -> None:
    """Bounded regular-file verification; no symlink, hardlink, unsafe mode or source drift."""
    if relative not in ({EXACT_C_PRISMA_DOC_PATH, "tests/test_c_prisma_doc_admission.py"} |
                        set(EXACT_C_PRISMA_WE3_DOC_SHA256)):
        raise BoundaryHold("C_PRISMA_UNREVIEWED_SOURCE_PATH")
    target = checkout
    for name in relative.split("/"):
        target = target / name
        if target.is_symlink():
            raise BoundaryHold("C_PRISMA_SYMLINK_ANCESTOR")
    limit = 100_000 if relative in EXACT_C_PRISMA_WE3_DOC_SHA256 else 20_000
    st = target.lstat()
    if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or
            st.st_uid != os.geteuid() or not 1 <= st.st_size <= limit or
            stat.S_IMODE(st.st_mode) & 0o022):
        raise BoundaryHold("C_PRISMA_SINGLE_FILE_REQUIRED")
    fd = os.open(target, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        live = os.fstat(fd)
        if ((live.st_dev, live.st_ino, live.st_size, live.st_mtime_ns) !=
                (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)):
            raise BoundaryHold("C_PRISMA_SOURCE_CHANGED_DURING_READ")
        content = os.read(fd, limit + 1)
    finally:
        os.close(fd)
    if len(content) != st.st_size or hashlib.sha256(content).hexdigest() != expected:
        if relative == EXACT_C_PRISMA_DOC_PATH:
            raise BoundaryHold("C_PRISMA_SHA256_DRIFT")
        if relative in EXACT_C_PRISMA_WE3_DOC_SHA256:
            raise BoundaryHold("C_PRISMA_REVIEWED_DOC_SHA256_DRIFT")
        raise BoundaryHold("C_PRISMA_TEST_SHA256_DRIFT")


def check_exact_c_prisma_doc_source(checkout: Path, repo: str, branch: str,
                                    base: str, changes: list[str]) -> None:
    """One C-reviewed documentation-only source transition, never a general Prisma rule."""
    if branch != EXACT_C_PRISMA_DOC_BRANCH or repo != "Emaren/app-prodn":
        raise BoundaryHold("C_PRISMA_SOURCE_BRANCH_OR_REPO")
    if base != EXACT_C_PRISMA_DOC_BASE:
        raise BoundaryHold("C_PRISMA_SOURCE_BASE")
    files = set(changes)
    if (len(files) != len(changes) or
            not EXACT_C_PRISMA_DOC_REQUIRED.issubset(files) or
            not files.issubset(EXACT_C_PRISMA_DOC_REQUIRED |
                               EXACT_C_PRISMA_DOC_OPTIONAL_DOCSV2)):
        raise BoundaryHold("C_PRISMA_CHANGED_FILE_SET")
    _exact_c_prisma_source_blob(checkout, EXACT_C_PRISMA_DOC_PATH,
                                EXACT_C_PRISMA_DOC_SHA256)
    _exact_c_prisma_source_blob(checkout, "tests/test_c_prisma_doc_admission.py",
                                EXACT_C_PRISMA_DOC_TEST_SHA256)
    for reviewed, expected in EXACT_C_PRISMA_WE3_DOC_SHA256.items():
        _exact_c_prisma_source_blob(checkout, reviewed, expected)


def _exact_c_scan_source_blob(checkout: Path, raw: str) -> None:
    expected = EXACT_C_SCAN_OS_HASHES.get(raw)
    if expected is None:
        raise BoundaryHold("C_SCAN_UNREVIEWED_PATH")
    p = checkout
    for name in raw.split("/"):
        p = p / name
        if p.is_symlink():
            raise BoundaryHold("C_SCAN_SYMLINK_ANCESTOR")
    st = p.lstat()
    if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or
            st.st_uid != os.geteuid() or not 1 <= st.st_size <= 20_000 or
            stat.S_IMODE(st.st_mode) & 0o022):
        raise BoundaryHold("C_SCAN_SINGLE_FILE")
    fd = os.open(p, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        live = os.fstat(fd)
        if (live.st_dev, live.st_ino, live.st_size, live.st_mtime_ns) != (
                st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns):
            raise BoundaryHold("C_SCAN_FILE_CHANGED")
        blob = os.read(fd, 20001)
    finally:
        os.close(fd)
    if len(blob) != st.st_size or hashlib.sha256(blob).hexdigest() != expected:
        raise BoundaryHold("C_SCAN_SHA256_DRIFT")


def check_exact_c_scan_os_source(checkout: Path, repo: str, branch: str,
                                 base: str, changes: list[str]) -> None:
    if branch != EXACT_C_SCAN_OS_BRANCH:
        raise BoundaryHold("C_SCAN_SOURCE_BRANCH")
    if repo != "Emaren/app-prodn":
        raise BoundaryHold("C_SCAN_SOURCE_REPO")
    if base != EXACT_C_SCAN_OS_BASE:
        raise BoundaryHold("C_SCAN_SOURCE_BASE")
    files = set(changes)
    if (len(files) != len(changes) or
        not EXACT_C_SCAN_OS_REQUIRED.issubset(files) or
        not files.issubset(EXACT_C_SCAN_OS_REQUIRED | EXACT_C_SCAN_OS_OPTIONAL_DOCS)):
        raise BoundaryHold("C_SCAN_CHANGED_FILE_SET")
    for raw in EXACT_C_SCAN_OS_HASHES:
        _exact_c_scan_source_blob(checkout, raw)


# Source-only B policy proposal for the exact frozen Chat/Clan candidate.
# This is not release, host, DB or financial authority. Never broaden SAFE_COMPONENT.
EXACT_CHAT_POLICY_BRANCH = "we2/chat1513-exact-policy-successor-20261126"
EXACT_CHAT_POLICY_BASE = "861795e9caba793eaacc76b2dd8550a06253aa23"
EXACT_CHAT_POLICY_FROZEN = "b712f8c1303d053a31a8e469ff7224c506df1d7a"
EXACT_CHAT_POLICY_ROUTE_PINS = {
    "app/clans/[slug]/page.tsx": "4be3a95b9db6964b3ba17db3b4d1fc3d1c475d621a6c560b3b3e56f2f04aac14",
    "app/api/clans/[slug]/route.ts": "dbd0f6d31e5335d2f68d0cb34cffe13f524019a7cbfe23f8b652eef7128daff1",
    "app/api/contact-emaren/attachments/[messageId]/route.ts": "8d904dc2d68514529409e7607bfa8db4f3fe7dc524248320adbecdb867dc20a5",
}
EXACT_CHAT_POLICY_REQUIRED = frozenset({
    "scripts/product_boundary_guard.py", "tests/test_product_boundary_guard.py",
})
EXACT_CHAT_POLICY_DOCS = frozenset({
    "docs/DOCUMENTATION_CONTROL_PLANE.md", "docs/document-registry.json",
})


def exact_chat_route_blob(checkout: Path, raw: str) -> None:
    expected = EXACT_CHAT_POLICY_ROUTE_PINS.get(raw)
    if expected is None:
        raise BoundaryHold("CHAT_UNREVIEWED_DYNAMIC_PATH")
    path = checkout
    # Only the three exact dictionary keys can reach this loop.
    for part in raw.split("/"):
        path = path / part
        if path.is_symlink():
            raise BoundaryHold("CHAT_DYNAMIC_SYMLINK")
    st = path.lstat()
    if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1
            or st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) & 0o022
            or not 1 <= st.st_size <= 250000):
        raise BoundaryHold("CHAT_DYNAMIC_FILE_AUTHORITY")
    key = lambda v: (v.st_dev, v.st_ino, v.st_uid, v.st_mode, v.st_nlink,
                     v.st_size, v.st_mtime_ns, v.st_ctime_ns)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        live = os.fstat(fd)
        data = os.read(fd, 250001)
        after = os.fstat(fd)
        final = path.lstat()
        if not key(st) == key(live) == key(after) == key(final):
            raise BoundaryHold("CHAT_DYNAMIC_INODE_RACE")
    finally:
        os.close(fd)
    if len(data) != st.st_size or hashlib.sha256(data).hexdigest() != expected:
        raise BoundaryHold("CHAT_DYNAMIC_SHA")


def exact_chat_policy_changes(checkout: Path, repo: str, branch: str,
                              base: str) -> list[str]:
    if (repo != "Emaren/app-prodn" or base != EXACT_CHAT_POLICY_BASE
            or branch not in (EXACT_CHAT_POLICY_BRANCH, "main")):
        raise BoundaryHold("CHAT_POLICY_CONTEXT")
    git(checkout, "merge-base", "--is-ancestor", base, EXACT_CHAT_POLICY_FROZEN)
    git(checkout, "merge-base", "--is-ancestor", EXACT_CHAT_POLICY_FROZEN, "HEAD")
    def rows(start, end):
        result = {}
        for row in git(checkout, "diff", "--name-status", "--no-renames", start, end, "--").splitlines():
            fields = row.split("\t")
            if len(fields) != 2 or fields[0] not in ("A", "M") or fields[1] in result:
                raise BoundaryHold("CHAT_POLICY_NONREGULAR_DELTA")
            result[fields[1]] = fields[0]
        return result
    original = rows(base, EXACT_CHAT_POLICY_FROZEN)
    delta = rows(EXACT_CHAT_POLICY_FROZEN, "HEAD")
    if (len(original) != 70 or not set(EXACT_CHAT_POLICY_ROUTE_PINS) <= set(original)
            or not EXACT_CHAT_POLICY_REQUIRED <= set(delta)
            or not set(delta) <= EXACT_CHAT_POLICY_REQUIRED | EXACT_CHAT_POLICY_DOCS):
        raise BoundaryHold("CHAT_POLICY_SUCCESSOR_SCOPE")
    changed = rows(base, "HEAD")
    if set(changed) != set(original) | set(delta):
        raise BoundaryHold("CHAT_POLICY_CHANGED_SCOPE")
    for name in changed:
        mode = git(checkout, "ls-files", "--stage", "--", name)
        if len(mode.splitlines()) != 1 or not mode.startswith(("100644 ", "100755 ")):
            raise BoundaryHold("CHAT_POLICY_FILE_MODE")
        if name in EXACT_CHAT_POLICY_ROUTE_PINS:
            exact_chat_route_blob(checkout, name)
        else:
            authorize_changed_source(checkout, base, name)
    return sorted(changed)


# Narrow source-only successor proposal: fixed deployed ancestor and exact
# correction commit. No host execution, merge, or release authority here.
EXACT_CHAT_FIX_BRANCH = "we3/chat1515-legacy-mutation-gate-20261127"
EXACT_CHAT_FIX_PREDECESSOR = "a56d09558ccce6fb6bbb3cfa16c51611b6af7338"
EXACT_CHAT_FIX_COMMIT = "2b5f0bde35fe6cba95a36fcfc51f163553ba0fd8"
EXACT_CHAT_FIX_REVIEW_DOCS = frozenset({
    "docs/PAGE_CHANGE_NOTICES.md",
    "docs/release/SESSION_B_3032_TWO_CYCLE_PROTECTED_RELEASE_AND_ROLLBACK_20261111.md",
    "docs/release/SESSION_B_C03_EXISTING_ONLY_STEAM_WEBSITE_CONTRACT_20261111.md",
    "docs/release/SESSION_B_MAINLINE_AND_APP_BACKLOG_RECONCILIATION_20261111.md",
    "docs/release/SESSION_B_PRE_C03_NONFINANCIAL_SITE_RELEASE_BOUNDARY_20261111.md",
    "docs/release/SESSION_B_V22_SOURCE_INSTALL_AND_UID650_PRODUCT_RELEASE_GATE_20261111.md",
})
EXACT_CHAT_FIX_PATHS = frozenset({
    "components/contact/ContactEmarenWorkspace.tsx",
    "components/contact/HeaderInboxControl.tsx", "components/contact/types.ts",
    "lib/restrictedDirectInboxDto.mjs", "docs/DIRECT_CHAT.md",
    "tests/direct-chat-legacy-mutation-gate.test.mts",
    "tests/restrictedDirectInboxDto.test.mjs",
})


def exact_chat_fix_changes(checkout: Path, repo: str, branch: str, base: str) -> list[str]:
    if (repo != "Emaren/app-prodn" or base != EXACT_CHAT_POLICY_BASE
            or branch not in (EXACT_CHAT_FIX_BRANCH, "main")):
        raise BoundaryHold("CHAT_FIX_CONTEXT")
    def names(start, end):
        result = set()
        for row in git(checkout, "diff", "--name-status", "--no-renames", start, end, "--").splitlines():
            parts = row.split("\t")
            if len(parts) != 2 or parts[0] not in ("A", "M") or parts[1] in result:
                raise BoundaryHold("CHAT_FIX_NONREGULAR_DELTA")
            result.add(parts[1])
        return result
    git(checkout, "merge-base", "--is-ancestor", base, EXACT_CHAT_POLICY_FROZEN)
    git(checkout, "merge-base", "--is-ancestor", EXACT_CHAT_POLICY_FROZEN, EXACT_CHAT_FIX_PREDECESSOR)
    if git(checkout, "rev-parse", EXACT_CHAT_FIX_COMMIT + "^") != EXACT_CHAT_FIX_PREDECESSOR:
        raise BoundaryHold("CHAT_FIX_PARENT")
    git(checkout, "merge-base", "--is-ancestor", EXACT_CHAT_FIX_COMMIT, "HEAD")
    original = names(base, EXACT_CHAT_POLICY_FROZEN)
    prior = names(EXACT_CHAT_POLICY_FROZEN, EXACT_CHAT_FIX_PREDECESSOR)
    correction = names(EXACT_CHAT_FIX_PREDECESSOR, EXACT_CHAT_FIX_COMMIT)
    policy = names(EXACT_CHAT_FIX_COMMIT, "HEAD")
    if (len(original) != 70 or not set(EXACT_CHAT_POLICY_ROUTE_PINS) <= original
            or not EXACT_CHAT_POLICY_REQUIRED <= prior
            or not prior <= EXACT_CHAT_POLICY_REQUIRED | EXACT_CHAT_POLICY_DOCS
            or correction != EXACT_CHAT_FIX_PATHS
            or not EXACT_CHAT_POLICY_REQUIRED <= policy
            or not policy <= EXACT_CHAT_POLICY_REQUIRED | EXACT_CHAT_POLICY_DOCS | EXACT_CHAT_FIX_REVIEW_DOCS):
        raise BoundaryHold("CHAT_FIX_SCOPE")
    changed = names(base, "HEAD")
    if changed != original | prior | correction | policy:
        raise BoundaryHold("CHAT_FIX_CHANGED_SCOPE")
    for name in changed:
        mode = git(checkout, "ls-files", "--stage", "--", name)
        if len(mode.splitlines()) != 1 or not mode.startswith(("100644 ", "100755 ")):
            raise BoundaryHold("CHAT_FIX_FILE_MODE")
        if name in EXACT_CHAT_POLICY_ROUTE_PINS:
            exact_chat_route_blob(checkout, name)
        else:
            authorize_changed_source(checkout, base, name)
    return sorted(changed)


# Exact source-only successor; no native socket, database or release admission.
EXACT_CHAT_ACK_BRANCH = "fix/chat1518-persistent-read-ack-20261127"
EXACT_CHAT_ACK_FROZEN = "fbf57db3bd97d56d1e2ed4e405d59c90635634d9"
EXACT_CHAT_ACK_CANDIDATE = "8015caa354aa735e4e12e3943146c491a8994d56"
EXACT_CHAT_ACK_PINS = {
    'app/api/contact-emaren/route.ts': '5d6d90f18cfaa009b189c0729529e1800c85279aba66d18aa81c78406ebd4b06',
    'bin/social-writer.mjs': '064cf564ea56a30a1722efcd24a90d747692427eb10114f7c9b637508aa812ad',
    'components/contact/ContactEmarenWorkspace.tsx': '47b2492d5bdc8ccba3c5ec5c6a99cd84679e2cab37597d94752cf7049946d66d',
    'components/contact/HeaderInboxControl.tsx': '2762ceedfc098d1ea2c2fcc302275721abf392124355346565f6f11ef16b21d2',
    'components/contact/acknowledgeVisibleRead.d.mts': 'cfe3056605c227e41bfc7cebbb4b5bcaad1d5a128fd11e5cba845743a6abb460',
    'components/contact/acknowledgeVisibleRead.mjs': 'be1edd1dfdee9c3713f1b2224ebc07f65619c4c7a6845ce73463e77ec27a27eb',
    'docs/DIRECT_CHAT.md': '1d7e09cd9916f4dabf2bfe8899373b855d18983b37624d19edcdbed793d1a2a6',
    'lib/socialReadAckCore.mjs': '8cf37cad4bdb75accdfb409aad1c277e8d59c6bb4f46faa4067e36dfbe56a558',
    'lib/socialWriterClient.ts': '2a3c67931872738b9006a3c84a3680a6ae2243b8d51b718508d12d674e34a389',
    'tests/acknowledgeVisibleRead.test.mjs': '2e3325f2ebfac14e710d6468045e4f38225d396d0cb1d81d0dad5caff0d5ffd6',
    'tests/social-writer-boundary.test.mjs': '3629383e68d65331a5185e4475de9be0a56b46ea469e8760132b4d043354846c',
    'tests/socialReadAckCore.test.mjs': 'ea810172e89db10232d4dec656fae1df880d42bd0b679dd9b501c2202f974c9c',
}
EXACT_CHAT_ACK_POLICY = frozenset({"scripts/product_boundary_guard.py", "tests/test_product_boundary_guard.py", "docs/DOCUMENTATION_CONTROL_PLANE.md", "docs/document-registry.json"})


def exact_chat_ack_changes(checkout: Path, repo: str, branch: str, base: str) -> list[str]:
    if repo != "Emaren/app-prodn" or base != EXACT_CHAT_POLICY_BASE or branch not in (EXACT_CHAT_ACK_BRANCH, "main"):
        raise BoundaryHold("CHAT_ACK_CONTEXT")
    return _exact_chat_ack_snapshot(checkout, base, "HEAD")


def _exact_chat_ack_snapshot(checkout: Path, base: str, endpoint: str) -> list[str]:
    def names(start, end):
        result = set()
        for row in git(checkout, "diff", "--name-status", "--no-renames", start, end, "--").splitlines():
            parts = row.split("\t")
            if len(parts) != 2 or parts[0] not in ("A", "M") or parts[1] in result:
                raise BoundaryHold("CHAT_ACK_NONREGULAR_DELTA")
            result.add(parts[1])
        return result
    git(checkout, "merge-base", "--is-ancestor", base, EXACT_CHAT_ACK_FROZEN)
    git(checkout, "merge-base", "--is-ancestor", EXACT_CHAT_ACK_FROZEN, EXACT_CHAT_ACK_CANDIDATE)
    git(checkout, "merge-base", "--is-ancestor", EXACT_CHAT_ACK_CANDIDATE, endpoint)
    inherited = names(base, EXACT_CHAT_ACK_FROZEN)
    if len(inherited) != 80 or names(EXACT_CHAT_ACK_FROZEN, EXACT_CHAT_ACK_CANDIDATE) != set(EXACT_CHAT_ACK_PINS):
        raise BoundaryHold("CHAT_ACK_FROZEN_SCOPE")
    policy = names(EXACT_CHAT_ACK_CANDIDATE, endpoint)
    if not {"scripts/product_boundary_guard.py", "tests/test_product_boundary_guard.py"} <= policy or not policy <= EXACT_CHAT_ACK_POLICY:
        raise BoundaryHold("CHAT_ACK_POLICY_SCOPE")
    changed = names(base, endpoint)
    if changed != inherited | set(EXACT_CHAT_ACK_PINS) | policy:
        raise BoundaryHold("CHAT_ACK_CHANGED_SCOPE")
    for name in changed:
        mode = git(checkout, "ls-files", "--stage", "--", name)
        if len(mode.splitlines()) != 1 or not mode.startswith(("100644 ", "100755 ")):
            raise BoundaryHold("CHAT_ACK_FILE_MODE")
        if name in EXACT_CHAT_POLICY_ROUTE_PINS:
            exact_chat_route_blob(checkout, name)
        elif name in EXACT_CHAT_ACK_PINS:
            path = checkout
            for part in relative_path(name).parts:
                path = path / part
                if path.is_symlink():
                    raise BoundaryHold("CHAT_ACK_SYMLINK")
            st = path.lstat()
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) & 0o022 or not 1 <= st.st_size <= 250000:
                raise BoundaryHold("CHAT_ACK_SOURCE_AUTHORITY")
            key = lambda v: (v.st_dev,v.st_ino,v.st_uid,v.st_mode,v.st_nlink,v.st_size,v.st_mtime_ns,v.st_ctime_ns)
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            try:
                live = os.fstat(fd); data = os.read(fd,250001); after = os.fstat(fd); final = path.lstat()
                if not key(st) == key(live) == key(after) == key(final):
                    raise BoundaryHold("CHAT_ACK_INODE_RACE")
            finally:
                os.close(fd)
            if len(data) != st.st_size or hashlib.sha256(data).hexdigest() != EXACT_CHAT_ACK_PINS[name]:
                raise BoundaryHold("CHAT_ACK_SHA")
        else:
            authorize_changed_source(checkout, base, name)
    return sorted(changed)


# Exact source-only continuation of the previously qualified Chat tree.
# Never changes path grammar, dynamic-route pins, native/DB privileges or permits.
EXACT_TRAFFIC_UI_BRANCH = "session-c/we3-traffic-observed-20261127"
EXACT_TRAFFIC_UI_PREDECESSOR = "bff845ac283af8182513b12f2bf5f17340f03eaa"
EXACT_TRAFFIC_UI_PREDECESSOR_TREE = "91df8d6a85aedb8710d2349f19cb9657c1322b00"
EXACT_TRAFFIC_UI_CANDIDATE = "4329d152c3813fb5380538b7c4b98a8b944c3c82"
EXACT_TRAFFIC_UI_TREE = "92009cfe67acca8ae3a6315d0b9e9b5b5bf46355"
EXACT_TRAFFIC_UI_PATHS = frozenset({
    "app/traffic/page.tsx", "config/kingdom-index-routes.json",
    "tests/provisional-traffic-separation.test.mts",
    "tests/public-observed-traffic.test.mts",
})
EXACT_TRAFFIC_UI_POLICY_PATHS = frozenset({
    "scripts/product_boundary_guard.py", "tests/test_product_boundary_guard.py",
    "lib/pageChangeManifest.generated.ts",
    "docs/DOCUMENTATION_CONTROL_PLANE.md", "docs/document-registry.json",
})
EXACT_TRAFFIC_UI_GENERATED_SHA = "385286cc7fd12c989f7db054dfe593037bf098f7d68ce55af650869cf8683b2c"


def _traffic_ui_modified_paths(checkout: Path, start: str, end: str) -> set[str]:
    result = set()
    for row in git(checkout, "diff", "--name-status", "--no-renames", start, end, "--").splitlines():
        parts = row.split("\t")
        if len(parts) != 2 or parts[0] != "M" or parts[1] in result:
            raise BoundaryHold("TRAFFIC_UI_NONMODIFICATION")
        result.add(parts[1])
    return result


def exact_traffic_ui_changes(checkout: Path, repo: str, branch: str, base: str) -> list[str]:
    if (repo != "Emaren/app-prodn" or base != EXACT_CHAT_POLICY_BASE
            or branch not in (EXACT_TRAFFIC_UI_BRANCH, "main")):
        raise BoundaryHold("TRAFFIC_UI_CONTEXT")
    return _exact_traffic_ui_snapshot(checkout, base, "HEAD")


def _exact_traffic_ui_snapshot(checkout: Path, base: str, endpoint: str) -> list[str]:
    return _exact_traffic_ui_snapshot_with_generated(checkout, base, endpoint, EXACT_TRAFFIC_UI_GENERATED_SHA)


def _exact_traffic_ui_snapshot_with_generated(checkout: Path, base: str, endpoint: str, generated_sha: str, *, successor_generated_sha: str | None = None) -> list[str]:
    if successor_generated_sha is not None and (endpoint != EXACT_TRAFFIC_SINGLE_PREDECESSOR or generated_sha != EXACT_TRAFFIC_SINGLE_GENERATED_SHA or successor_generated_sha != EXACT_TRAFFIC_RECONSTRUCTED_GENERATED_SHA):
        raise BoundaryHold("TRAFFIC_RECONSTRUCTED_GENERATED_CONTEXT")
    if generated_sha != EXACT_TRAFFIC_UI_GENERATED_SHA:
        if endpoint != EXACT_TRAFFIC_SINGLE_PREDECESSOR or generated_sha != EXACT_TRAFFIC_SINGLE_GENERATED_SHA:
            raise BoundaryHold("TRAFFIC_SINGLE_GENERATED_CONTEXT")
        frozen = subprocess.check_output(["git","-C",str(checkout),"show",endpoint+":lib/pageChangeManifest.generated.ts"], timeout=15)
        if hashlib.sha256(frozen).hexdigest() != EXACT_TRAFFIC_UI_GENERATED_SHA:
            raise BoundaryHold("TRAFFIC_SINGLE_GENERATED_PREDECESSOR_SHA")
    if (git(checkout, "rev-parse", EXACT_TRAFFIC_UI_PREDECESSOR + "^{tree}") != EXACT_TRAFFIC_UI_PREDECESSOR_TREE
            or git(checkout, "rev-parse", EXACT_TRAFFIC_UI_CANDIDATE + "^{tree}") != EXACT_TRAFFIC_UI_TREE):
        raise BoundaryHold("TRAFFIC_UI_TREE_PIN")
    git(checkout, "merge-base", "--is-ancestor", EXACT_TRAFFIC_UI_PREDECESSOR, EXACT_TRAFFIC_UI_CANDIDATE)
    git(checkout, "merge-base", "--is-ancestor", EXACT_TRAFFIC_UI_CANDIDATE, endpoint)
    if _traffic_ui_modified_paths(checkout, EXACT_TRAFFIC_UI_PREDECESSOR, EXACT_TRAFFIC_UI_CANDIDATE) != EXACT_TRAFFIC_UI_PATHS:
        raise BoundaryHold("TRAFFIC_UI_FROZEN_SCOPE")
    policy = _traffic_ui_modified_paths(checkout, EXACT_TRAFFIC_UI_CANDIDATE, endpoint)
    if policy != EXACT_TRAFFIC_UI_POLICY_PATHS:
        raise BoundaryHold("TRAFFIC_UI_POLICY_SCOPE")
    # Re-run the prior exact Chat checks on its immutable endpoint, with all
    # protected route/content readbacks still made against the current checkout.
    inherited = set(_exact_chat_ack_snapshot(checkout, base, EXACT_TRAFFIC_UI_PREDECESSOR))
    for name in EXACT_TRAFFIC_UI_PATHS | policy:
        authorize_changed_source(checkout, base, name)
        path = checkout
        for part in relative_path(name).parts:
            path = path / part
            if path.is_symlink():
                raise BoundaryHold("TRAFFIC_UI_SYMLINK")
        st = path.lstat()
        if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1
                or st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) & 0o022):
            raise BoundaryHold("TRAFFIC_UI_SOURCE_CUSTODY")
        mode = git(checkout, "ls-files", "--stage", "--", name)
        if len(mode.splitlines()) != 1 or not mode.startswith("100644 "):
            raise BoundaryHold("TRAFFIC_UI_INDEX_MODE")
        if name == "lib/pageChangeManifest.generated.ts":
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            try:
                live = os.fstat(fd)
                data = os.read(fd, 250001)
                after = os.fstat(fd)
                key = lambda v: (v.st_dev, v.st_ino, v.st_uid, v.st_mode, v.st_nlink, v.st_size, v.st_mtime_ns, v.st_ctime_ns)
                if not key(st) == key(live) == key(after) == key(path.lstat()):
                    raise BoundaryHold("TRAFFIC_UI_GENERATED_RACE")
            finally:
                os.close(fd)
            if len(data) != st.st_size or hashlib.sha256(data).hexdigest() != (successor_generated_sha or generated_sha):
                raise BoundaryHold("TRAFFIC_UI_GENERATED_SHA")
    return sorted(inherited | EXACT_TRAFFIC_UI_PATHS | policy)


# Exact successor admission, source-only. Original path grammar and inherited
# protected-route readbacks remain unchanged; no broader branch exemption.
EXACT_TRAFFIC_SINGLE_BRANCH = "session-c/we3-traffic-single-canonical-20261127"
EXACT_TRAFFIC_SINGLE_PREDECESSOR = "0d1f1cc3a7e0437740cc3623c29b9e2b28ec2cfc"
EXACT_TRAFFIC_SINGLE_PREDECESSOR_TREE = "212c7829158c0ad13d49826b4fc4d855ed1a9aeb"
EXACT_TRAFFIC_SINGLE_CANDIDATE = "a385b33b434ab834e6ad406b625d5a2fcc8167f5"
EXACT_TRAFFIC_SINGLE_TREE = "a9d8c0b2284c975283b79619c44b6b066238bf03"
EXACT_TRAFFIC_SINGLE_PATHS = EXACT_TRAFFIC_UI_PATHS | frozenset({
    "docs/DOCUMENTATION_CONTROL_PLANE.md", "docs/document-registry.json",
})
EXACT_TRAFFIC_SINGLE_GENERATED_SHA = "a45f3b5c13cdc91df2d806bf23272834f685c485ac326201a3c3cb0b7f2eb84d"
EXACT_TRAFFIC_SINGLE_POLICY = frozenset({
    "lib/pageChangeManifest.generated.ts",
    "scripts/product_boundary_guard.py", "tests/test_product_boundary_guard.py",
    "docs/DOCUMENTATION_CONTROL_PLANE.md", "docs/document-registry.json",
})


def exact_traffic_single_changes(checkout: Path, repo: str, branch: str, base: str) -> list[str]:
    if repo != "Emaren/app-prodn" or base != EXACT_CHAT_POLICY_BASE or branch != EXACT_TRAFFIC_SINGLE_BRANCH:
        raise BoundaryHold("TRAFFIC_SINGLE_CONTEXT")
    return _exact_traffic_single_snapshot(checkout, base, "HEAD")


def _exact_traffic_single_snapshot(checkout: Path, base: str, final_endpoint: str) -> list[str]:
    if final_endpoint not in ("HEAD", EXACT_TRAFFIC_RECONSTRUCTED_PARENT):
        raise BoundaryHold("TRAFFIC_SINGLE_ENDPOINT")
    for endpoint, tree in ((EXACT_TRAFFIC_SINGLE_PREDECESSOR, EXACT_TRAFFIC_SINGLE_PREDECESSOR_TREE),
                           (EXACT_TRAFFIC_SINGLE_CANDIDATE, EXACT_TRAFFIC_SINGLE_TREE)):
        if git(checkout, "rev-parse", endpoint + "^{tree}") != tree:
            raise BoundaryHold("TRAFFIC_SINGLE_TREE_PIN")
    git(checkout, "merge-base", "--is-ancestor", EXACT_TRAFFIC_SINGLE_PREDECESSOR, EXACT_TRAFFIC_SINGLE_CANDIDATE)
    git(checkout, "merge-base", "--is-ancestor", EXACT_TRAFFIC_SINGLE_CANDIDATE, final_endpoint)
    if _traffic_ui_modified_paths(checkout, EXACT_TRAFFIC_SINGLE_PREDECESSOR, EXACT_TRAFFIC_SINGLE_CANDIDATE) != EXACT_TRAFFIC_SINGLE_PATHS:
        raise BoundaryHold("TRAFFIC_SINGLE_FROZEN_SCOPE")
    if _traffic_ui_modified_paths(checkout, EXACT_TRAFFIC_SINGLE_CANDIDATE, final_endpoint) != EXACT_TRAFFIC_SINGLE_POLICY:
        raise BoundaryHold("TRAFFIC_SINGLE_POLICY_SCOPE")
    inherited = set(_exact_traffic_ui_snapshot_with_generated(checkout, base, EXACT_TRAFFIC_SINGLE_PREDECESSOR, EXACT_TRAFFIC_SINGLE_GENERATED_SHA, successor_generated_sha=EXACT_TRAFFIC_RECONSTRUCTED_GENERATED_SHA if final_endpoint == EXACT_TRAFFIC_RECONSTRUCTED_PARENT else None))
    for name in EXACT_TRAFFIC_SINGLE_PATHS | EXACT_TRAFFIC_SINGLE_POLICY:
        authorize_changed_source(checkout, base, name)
        path = checkout
        for part in relative_path(name).parts:
            path = path / part
            if path.is_symlink():
                raise BoundaryHold("TRAFFIC_SINGLE_SYMLINK")
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) & 0o022:
            raise BoundaryHold("TRAFFIC_SINGLE_CUSTODY")
        mode = git(checkout, "ls-files", "--stage", "--", name)
        if len(mode.splitlines()) != 1 or not mode.startswith("100644 "):
            raise BoundaryHold("TRAFFIC_SINGLE_INDEX_MODE")
    return sorted(inherited | EXACT_TRAFFIC_SINGLE_PATHS | EXACT_TRAFFIC_SINGLE_POLICY)


# Proposed exact source successor: only the frozen Traffic delta, no new
# protected route, command, native installation or financial authorization.
EXACT_TRAFFIC_RECONSTRUCTED_BRANCH = "session-c/traffic-reconstructed-graph-20261128"
EXACT_TRAFFIC_RECONSTRUCTED_PARENT = "15c693d141640ae51dea416ae996b3e3c0357c0f"
EXACT_TRAFFIC_RECONSTRUCTED_PARENT_TREE = "8016e155d6b63257cd5224944ce7ff41d79de83d"
EXACT_TRAFFIC_RECONSTRUCTED_CANDIDATE = "3fa5eaecd935c81639d9a406f4bc52dfbd4241b7"
EXACT_TRAFFIC_RECONSTRUCTED_TREE = "b4af83a14c41287b980e44c643d08fa41d044103"
EXACT_TRAFFIC_RECONSTRUCTED_GENERATED_SHA = "56dc8234e0a41ba9240c46e8d9635d96e973a5a8f20809e1866d034e51e42dfe"
EXACT_TRAFFIC_RECONSTRUCTED_DELTA = {
 "app/traffic/page.tsx":"M", "components/observatory/PremiumTimeSeriesChart.tsx":"M",
 "config/kingdom-index-routes.json":"M", "docs/DOCUMENTATION_CONTROL_PLANE.md":"M",
 "docs/TRAFFIC_RECONSTRUCTED_DISPLAY_20261128.md":"A", "docs/document-registry.json":"M",
 "lib/pageChangeManifest.generated.ts":"M", "lib/reconstructedTraffic.ts":"A",
 "lib/trafficChartCalendar.ts":"M", "tests/provisional-traffic-separation.test.mts":"M",
 "tests/public-traffic.test.mts":"M", "tests/reconstructed-traffic.test.mts":"A",
 "tests/traffic-sensors-contract.test.mts":"M",
}
EXACT_TRAFFIC_RECONSTRUCTED_POLICY = frozenset({"scripts/product_boundary_guard.py","tests/test_product_boundary_guard.py","docs/document-registry.json","docs/DOCUMENTATION_CONTROL_PLANE.md"})


def exact_traffic_reconstructed_changes(checkout: Path, repo: str, branch: str, base: str) -> list[str]:
    if (repo,branch,base) != ("Emaren/app-prodn",EXACT_TRAFFIC_RECONSTRUCTED_BRANCH,EXACT_CHAT_POLICY_BASE):
        raise BoundaryHold("TRAFFIC_RECONSTRUCTED_CONTEXT")
    parent,candidate=EXACT_TRAFFIC_RECONSTRUCTED_PARENT,EXACT_TRAFFIC_RECONSTRUCTED_CANDIDATE
    for endpoint,tree in ((parent,EXACT_TRAFFIC_RECONSTRUCTED_PARENT_TREE),(candidate,EXACT_TRAFFIC_RECONSTRUCTED_TREE)):
        if git(checkout,"rev-parse",endpoint+"^{tree}")!=tree:
            raise BoundaryHold("TRAFFIC_RECONSTRUCTED_TREE")
    git(checkout,"merge-base","--is-ancestor",parent,candidate)
    git(checkout,"merge-base","--is-ancestor",candidate,"HEAD")
    rows=git(checkout,"diff","--name-status","--no-renames",parent,candidate,"--").splitlines()
    if sorted(rows)!=sorted(v+"\t"+k for k,v in EXACT_TRAFFIC_RECONSTRUCTED_DELTA.items()):
        raise BoundaryHold("TRAFFIC_RECONSTRUCTED_DELTA")
    policy=_traffic_ui_modified_paths(checkout,candidate,"HEAD")
    if not {"scripts/product_boundary_guard.py","tests/test_product_boundary_guard.py"}<=policy or not policy<=EXACT_TRAFFIC_RECONSTRUCTED_POLICY:
        raise BoundaryHold("TRAFFIC_RECONSTRUCTED_POLICY")
    # Validate the old generated input against its original immutable endpoint.
    frozen=subprocess.check_output(["git","-C",str(checkout),"show",parent+":lib/pageChangeManifest.generated.ts"],timeout=15)
    if hashlib.sha256(frozen).hexdigest()!=EXACT_TRAFFIC_SINGLE_GENERATED_SHA:
        raise BoundaryHold("TRAFFIC_RECONSTRUCTED_OLD_GENERATED")
    inherited=set(_exact_traffic_single_snapshot(checkout,base,parent))
    for name in set(EXACT_TRAFFIC_RECONSTRUCTED_DELTA)|policy:
        authorize_changed_source(checkout,base,name)
        path=checkout
        for part in relative_path(name).parts:
            path=path/part
            if path.is_symlink():raise BoundaryHold("TRAFFIC_RECONSTRUCTED_SYMLINK")
        st=path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)&0o022 or not 0<st.st_size<=2_000_000:
            raise BoundaryHold("TRAFFIC_RECONSTRUCTED_CUSTODY")
        mode=git(checkout,"ls-files","--stage","--",name)
        if len(mode.splitlines())!=1 or not mode.startswith("100644 "):
            raise BoundaryHold("TRAFFIC_RECONSTRUCTED_MODE")
        if name not in policy:
            frozen_blob=git(checkout,"rev-parse",candidate+":"+name)
            if git(checkout,"rev-parse","HEAD:"+name)!=frozen_blob or git(checkout,"hash-object","--",name)!=frozen_blob:
                raise BoundaryHold("TRAFFIC_RECONSTRUCTED_BLOB")
    result=inherited|set(EXACT_TRAFFIC_RECONSTRUCTED_DELTA)|policy
    if set(git(checkout,"diff","--name-only",base,"HEAD","--").splitlines())!=result:
        raise BoundaryHold("TRAFFIC_RECONSTRUCTED_UNION")
    return sorted(result)



# Exact proposed seamless-chart successor of the production-qualified #1523
# tree. No expansion of the general PRODUCT allowlist or native authority.
EXACT_TRAFFIC_SEAMLESS_BRANCH = "session-c/traffic-seamless-graph-20261128"
EXACT_TRAFFIC_SEAMLESS_PARENT = "a0ef21a6ac0f682fa7cc147629afff8b2837be75"
EXACT_TRAFFIC_SEAMLESS_PARENT_TREE = "551b38a642b2efdbc9dac94e50f9f5b48187b780"
EXACT_TRAFFIC_SEAMLESS_CANDIDATE = "dbbf57462a3d905941c26b6b0230abd0040f075c"
EXACT_TRAFFIC_SEAMLESS_TREE = "ed82e64dc369a33fdccefadda62a0c830777189b"
EXACT_TRAFFIC_SEAMLESS_DELTA = frozenset({
    "lib/trafficChartCalendar.ts", "tests/reconstructed-traffic.test.mts",
    "docs/TRAFFIC_RECONSTRUCTED_DISPLAY_20261128.md", "docs/document-registry.json",
})
EXACT_TRAFFIC_SEAMLESS_POLICY = frozenset({
    "scripts/product_boundary_guard.py", "tests/test_product_boundary_guard.py",
    "docs/document-registry.json", "docs/DOCUMENTATION_CONTROL_PLANE.md",
})


def exact_traffic_seamless_changes(checkout: Path, repo: str, branch: str, base: str) -> list[str]:
    if (repo, branch, base) != ("Emaren/app-prodn", EXACT_TRAFFIC_SEAMLESS_BRANCH, EXACT_CHAT_POLICY_BASE):
        raise BoundaryHold("TRAFFIC_SEAMLESS_CONTEXT")
    parent, candidate = EXACT_TRAFFIC_SEAMLESS_PARENT, EXACT_TRAFFIC_SEAMLESS_CANDIDATE
    for endpoint, tree in ((parent, EXACT_TRAFFIC_SEAMLESS_PARENT_TREE),
                           (candidate, EXACT_TRAFFIC_SEAMLESS_TREE)):
        if git(checkout, "rev-parse", endpoint + "^{tree}") != tree:
            raise BoundaryHold("TRAFFIC_SEAMLESS_TREE")
    git(checkout, "merge-base", "--is-ancestor", base, parent)
    git(checkout, "merge-base", "--is-ancestor", parent, candidate)
    git(checkout, "merge-base", "--is-ancestor", candidate, "HEAD")
    if _traffic_ui_modified_paths(checkout, parent, candidate) != EXACT_TRAFFIC_SEAMLESS_DELTA:
        raise BoundaryHold("TRAFFIC_SEAMLESS_DELTA")
    if _traffic_ui_modified_paths(checkout, candidate, "HEAD") != EXACT_TRAFFIC_SEAMLESS_POLICY:
        raise BoundaryHold("TRAFFIC_SEAMLESS_POLICY")
    for name in EXACT_TRAFFIC_SEAMLESS_DELTA | EXACT_TRAFFIC_SEAMLESS_POLICY:
        authorize_changed_source(checkout, base, name)
        path = checkout
        for part in relative_path(name).parts:
            path = path / part
            if path.is_symlink():
                raise BoundaryHold("TRAFFIC_SEAMLESS_SYMLINK")
        st = path.lstat()
        if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_uid != os.geteuid()
                or stat.S_IMODE(st.st_mode) & 0o022 or not 0 < st.st_size <= 2_000_000):
            raise BoundaryHold("TRAFFIC_SEAMLESS_CUSTODY")
        mode = git(checkout, "ls-files", "--stage", "--", name)
        if len(mode.splitlines()) != 1 or not mode.startswith("100644 "):
            raise BoundaryHold("TRAFFIC_SEAMLESS_MODE")
        frozen = git(checkout, "rev-parse", (candidate if name in EXACT_TRAFFIC_SEAMLESS_DELTA - EXACT_TRAFFIC_SEAMLESS_POLICY else "HEAD") + ":" + name)
        if git(checkout, "rev-parse", "HEAD:" + name) != frozen or git(checkout, "hash-object", "--", name) != frozen:
            raise BoundaryHold("TRAFFIC_SEAMLESS_BLOB")
    # All inherited source is the exact immutable #1523 tree; the two diffs
    # above prohibit any additional path, deletion, rename or mode change.
    inherited = set(git(checkout, "diff", "--name-only", base, parent, "--").splitlines())
    result = inherited | EXACT_TRAFFIC_SEAMLESS_DELTA | EXACT_TRAFFIC_SEAMLESS_POLICY
    if set(git(checkout, "diff", "--name-only", base, "HEAD", "--").splitlines()) != result:
        raise BoundaryHold("TRAFFIC_SEAMLESS_UNION")
    return sorted(result)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", required=True)
    args = parser.parse_args()
    try:
        ci = os.environ.get("GITHUB_ACTIONS") == "true"
        repo_name = os.environ["BOUNDARY_REPOSITORY"]
        sha = os.environ["BOUNDARY_HEAD_SHA"]
        branch = os.environ["BOUNDARY_BRANCH"]
        base = os.environ["BOUNDARY_BASE_SHA"]
        checkout = Path(os.environ.get("GITHUB_WORKSPACE", ".")).resolve(strict=True)
        product_root = Path(os.environ.get("PRODUCT_BOUNDARY_ROOT", str(Path.home() / "projects" / "AoE2WAR-LANES" / "PRODUCT")))
        receipt = check_checkout(checkout, repo_name, sha, branch, product_root, ci=ci)
        if branch == EXACT_TRAFFIC_SEAMLESS_BRANCH:
            receipt["changed_files"] = exact_traffic_seamless_changes(checkout,repo_name,branch,base)
        elif branch == EXACT_TRAFFIC_RECONSTRUCTED_BRANCH:
            receipt["changed_files"] = exact_traffic_reconstructed_changes(checkout,repo_name,branch,base)
        elif branch == EXACT_TRAFFIC_SINGLE_BRANCH:
            receipt["changed_files"] = exact_traffic_single_changes(checkout,repo_name,branch,base)
        elif branch == EXACT_TRAFFIC_UI_BRANCH or (branch == "main" and base == EXACT_CHAT_POLICY_BASE and "app/traffic/page.tsx" in git(checkout,"diff","--name-only",base,"HEAD","--").splitlines() and "lib/socialReadAckCore.mjs" in git(checkout,"diff","--name-only",base,"HEAD","--").splitlines()):
            receipt["changed_files"] = exact_traffic_ui_changes(checkout,repo_name,branch,base)
        elif branch == EXACT_CHAT_ACK_BRANCH or (branch == "main" and base == EXACT_CHAT_POLICY_BASE and "lib/socialReadAckCore.mjs" in git(checkout,"diff","--name-only",base,"HEAD","--").splitlines()):
            receipt["changed_files"] = exact_chat_ack_changes(checkout,repo_name,branch,base)
        elif (branch == EXACT_CHAT_FIX_BRANCH or (branch == "main" and base == EXACT_CHAT_POLICY_BASE and "tests/direct-chat-legacy-mutation-gate.test.mts" in git(checkout, "diff", "--name-only", base, "HEAD", "--").splitlines())):
            receipt["changed_files"] = exact_chat_fix_changes(checkout, repo_name, branch, base)
        elif (branch == EXACT_CHAT_POLICY_BRANCH or
                (branch == "main" and base == EXACT_CHAT_POLICY_BASE
                 and any(p in git(checkout, "diff", "--name-only", base, "HEAD", "--").splitlines()
                         for p in EXACT_CHAT_POLICY_ROUTE_PINS))):
            receipt["changed_files"] = exact_chat_policy_changes(checkout, repo_name, branch, base)
        elif (branch == EXACT_B_WATCHER_BRANCH or
                (branch == "main" and base == EXACT_B_WATCHER_BASE
                 and any(p in git(checkout, "diff", "--name-only", base, "HEAD", "--").splitlines()
                         for p in EXACT_B_WATCHER_SQL))):
            check_exact_b_watcher_context(checkout, repo_name, branch, base, sha, ci=ci)
            receipt["changed_files"] = exact_b_watcher_changes(checkout, base)
        else:
            receipt["changed_files"] = changed_source(checkout, base)
        check_exact_we2_factory_source(
            checkout,repo_name,branch,base,receipt["changed_files"])
        check_exact_we2_factory_retention_source(
            checkout,repo_name,branch,base,receipt["changed_files"])
        check_exact_we2_factory_data_source(
            checkout,repo_name,branch,base,receipt["changed_files"])
        check_exact_we2_factory_v3_receipt_source(
            checkout,repo_name,branch,base,receipt["changed_files"])
        check_exact_we2_v3_public_source(
            checkout,repo_name,branch,base,receipt["changed_files"])
        check_exact_we2_storage_source(
            checkout,repo_name,branch,base,receipt["changed_files"])
        check_exact_we2_bridge_source(
            checkout,repo_name,branch,base,receipt["changed_files"])
        if branch == EXACT_C_PRISMA_DOC_BRANCH:
            check_exact_c_prisma_doc_source(
                checkout,repo_name,branch,base,receipt["changed_files"])
        if branch == EXACT_C_SCAN_OS_BRANCH:
            check_exact_c_scan_os_source(
                checkout,repo_name,branch,base,receipt["changed_files"])
        receipt.update(status="PASS_SOURCE_POLICY_ONLY", os_denial_proven=False)
        print(json.dumps(receipt, sort_keys=True))
        return 0
    except (BoundaryHold, KeyError, OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "HOLD_PRODUCT_BOUNDARY", "reason": str(exc)}), file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
