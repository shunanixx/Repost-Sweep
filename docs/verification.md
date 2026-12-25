# Release checks · v1
Maintainer sequence. T1 (AC1) test portable startup with mocked ADB. T2 (AC2) run python3 -m unittest -v against synthetic menus, timing and batch boundaries. T3 (AC3) render artwork, check relative references and extract the archive. Initial baseline passed five tests.

T1 and T2 passed. Startup and check-mode tests initially failed without preflight. A regression test exposed frame capture during navigation. The XML-only implementation passes all seven offline tests and Ruff. T3 passed local SVG rendering, relative file checks and a scan for private paths and identifiers.

No hardware run of this release or 500-action trial. The five-second target is unverified with XML-only navigation. Next hardware check is python3 reposts.py --check on the supported layout.

v2 T4. Test pacing and transient UI states first, then measure on Moto G05. Preserve the standard ADB path for unsupported devices.

T4. Initial tests failed without readiness polling. Moto G05 trial 1 measured 3.1, 3.0 and 3.2 seconds. Targeted Share lookup measured 2.3, 1.9 and 1.8 seconds. Tap timings only. No full batch or server verification.

Resume fix. Moto G05 started in an open video. Suppressing one swipe reproduced the inactive repost state. Recovery advanced and sent one removal tap. No server verification or long batch.
