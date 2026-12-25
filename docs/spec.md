# Repost Sweep · v1
Ready for development. A Linux user removes their own TikTok reposts over USB. Keep the English Moto G05 layout, 500-tap cap, five-second target and no post-tap verification. Only transient UI data is needed. No account login or private APIs. UI changes and delayed sync can lead to missed actions.
- AC1. On a clean checkout, use adb from PATH. Missing adb or incompatible display stops before tapping.
- AC2. Check mode never deletes. Only an unambiguous Delete repost button qualifies. Count attempts.
- AC3. An English guide and local diagrams render from a self-contained repository. No personal dumps or binaries.

v2 AC4. Reuse a USB UI reader, no fixed five-second wait, screenshots or network listener. Stop on unknown UI. Keep the cap and exact menu checks.
