# Member rollout: draft, not ready for production

This feature is disabled unless `MEMBER_ENABLED=1` and a valid public member-project configuration is supplied. Use a separate project from I3 staging. Never expose a service key to the browser. Apply `supabase_member_production.sql` only after review. Preview can use the existing staging project; production refuses the known I3 staging project.

The implementation offers explicit save/restore of selected local data, a manually entered simulated portfolio, per-user stock votes, password recovery and account deletion. The portfolio is not connected to a broker or market prices. Save/restore replaces the chosen copy after confirmation. Local data remains on the device after sign out or account deletion. The member session ends when the tab closes or the token expires.

The deletion UI requests the current password, then calls an owner-only database function that accepts only recently issued tokens. The database freshness check is not proof of a password re-entry for a direct API caller. Review whether this meets the deployment's reauthentication requirements.

On 18 December, Chrome tests against a local application connected to the real staging project covered login, saving and restoring workspace data, portfolio creation, voting, separation of two accounts, and deletion of a test account. Test accounts and their data were removed afterwards. Database tests checked row-level isolation and aggregate votes. This is not a hosted Preview test.

Before release: verify signup and email confirmation delivery and redirects; test the entire password recovery email flow and expired link, account deletion with another device/session, anonymous access, browser flows in hosted Preview, concurrent updates and error handling, privacy and operational ownership. Configure signup abuse protection, a separate production member project, backups, Auth email, allowed redirect URLs and incident procedures. Do not enable production or merge until these checks are complete and release has been reviewed.
