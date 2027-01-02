"""Guards the Settings map (desktop static/views.js, phone mobile/app.js).

Settings was reorganised into six sections. These checks make sure every page in the map renders,
every link points at a real page, and no control that existed before the reorganisation was dropped.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VIEWS = (ROOT / "static" / "views.js").read_text(encoding="utf-8")
MOBILE = (ROOT / "mobile" / "app.js").read_text(encoding="utf-8")


def _settings_region(src):
    a = src.index("function renderSettings(")
    m = re.search(r"\n  function (?!renderSettings)\w+\(", src[a + 100:])
    gs = src.index("function renderGlobalSearchCard")
    am = src.index("function renderAppsModules(")  # Settings -> Apps & Modules page (its own function, before renderSettings)
    return src[a:a + 100 + m.start()] + src[gs:src.index("function renderHealthTabs")] + src[am:a]


# Controls (form field names and element ids) the Settings pages had before the reorganisation.
# (Apps & Modules replaced the scattered on/off switches: the old sections form, Master Control Center form and the
# cycle/diet checkboxes are gone on purpose; every switch now lives on the Apps & Modules page.)
FROZEN_NAMES = ['age_50_plus', 'analyst_density', 'apply_quota_to_users', 'auth_mode', 'auto_backup_dir',
 'auto_backup_enabled', 'auto_backup_interval_hours', 'auto_backup_keep_count',
 'auto_fetch_stock_prices', 'auto_log_paystub_tx', 'auto_log_spark_tx',
 'auto_process_subscriptions', 'category', 'chart_show_grid', 'chart_show_points',
 'chart_smooth_lines', 'checkin_auto_meds', 'checkin_midday_time', 'checkin_morning_time',
 'checkin_reminder_time', 'checkin_schedule', 'checkin_show_tx_adder', 'checkin_sleep_goal_hrs',
 'checkin_steps_goal', 'checkin_water_goal_oz', 'color', 'confirm', 'credit_checkin_days',
 'credit_target_score', 'credit_util_target_pct', 'currency', 'date_format',
 'dedup_csv_overlap', 'default_quota_mb', 'default_split_pct', 'default_start_view',
 'device_name', 'direct_app_id', 'direct_cert_path', 'direct_client_id', 'direct_env',
 'direct_key_path', 'direct_secret', 'email', 'email_allow_links', 'email_always_bcc',
 'email_auto_load_images', 'email_group_by', 'email_layout', 'email_mark_read_open',
 'email_notif_enabled', 'email_per_page', 'email_poll_mins', 'email_reader_theme',
 'email_reader_zoom', 'email_shortcuts_enabled', 'email_show_avatars', 'email_show_size',
 'email_sort', 'email_thread_grouping', 'email_warn_no_subject', 'emergency_fund_goal', 'emoji',
 'employer_name', 'employer_pay_freq', 'filing_status', 'fitness_nav_mode', 'focus_level',
 'garmin_auto_sync', 'garmin_lookback_days', 'garmin_sync_wellness', 'group', 'icon',
 'ira_annual_limit', 'is_tax_deductible', 'key_source', 'kind', 'label', 'lock_date',
 'mail_local_store', 'max_backups_per_user', 'max_revisions', 'max_upload_mb', 'member_id',
 'mileage_rate_custom', 'mileage_rate_mode', 'mode', 'my_day_spark_schedule', 'name',
 'notif_assignments', 'notif_bills', 'notif_check_interval_mins', 'notif_checkin',
 'notif_enabled', 'notif_gig', 'notif_quiet_end', 'notif_quiet_start', 'notif_reminder_devices',
 'notif_reminders', 'notif_routines', 'notif_shopping', 'notif_spark_odo', 'notif_vehicles',
 'notif_workouts', 'passphrase', 'password', 'pattern', 'plaid_mode', 'proxy_server_url',
 'push_locked_broadcast_enabled', 'push_locked_broadcast_titles', 'reason', 'record_id',
 'refresh_hours', 'remember_key', 'reminder_time', 'replace_oldest', 'role', 'schedule',
 'scope', 'secondary_client_id', 'secondary_env', 'secondary_label', 'secondary_secret',
 'secret', 'server_url', 'smart_saved_suggestions_enabled', 'split_pct', 'state_name',
 'state_tax_rate', 'sync_balances', 'sync_on_launch', 'table_name', 'target',
 'tax_savings_pct_spark', 'tax_season_flash_enabled', 'tax_season_force_show', 'tax_year',
 'teller_mode', 'theme', 'tx_type', 'ui_font_scale', 'ui_high_contrast_focus',
 'ui_reduce_motion', 'ui_simple_hide_charts', 'ui_simple_hints', 'upkeep_due_soon_days',
 'user_name', 'username', 'vault_clip_clear_sec', 'vault_warn_days', 'vehicle_due_soon_miles',
 'weekly_income_goal', 'weekly_limit', 'weekly_spending_budget']
FROZEN_IDS = ['acct-adv-details', 'adv-history-acc-sel', 'advanced-settings-form', 'app-icon-live-preview',
 'auto-backup-form', 'btn-adv-fix-history', 'btn-adv-fw-mark-all', 'btn-adv-fw-reset-all',
 'btn-apply-all-rules', 'btn-apply-custom-theme', 'btn-auto-upd-main', 'btn-br-refresh',
 'btn-create-shortcut', 'btn-delete-sample-data', 'btn-deps-install-all', 'btn-deps-recheck',
 'btn-desk-push-sched-sync', 'btn-desktop-redo-setup', 'btn-desktop-redo-setup-themes',
 'btn-desktop-shortcut', 'btn-dev-add-hub-link', 'btn-dev-ai-integration', 'btn-dev-all-fields',
 'btn-dev-auto-restart', 'btn-dev-auto-upd-10m', 'btn-dev-auto-upd-alpha',
 'btn-dev-auto-upd-beta', 'btn-dev-backup-now', 'btn-dev-classic-settings', 'btn-dev-copy-diag',
 'btn-dev-credit-helper', 'btn-dev-credit-open', 'btn-dev-db-browse', 'btn-dev-db-refresh',
 'btn-dev-db-schema', 'btn-dev-everything-tab', 'btn-dev-files-refresh',
 'btn-dev-fresh-install', 'btn-dev-hard-reload', 'btn-dev-legacy-vault', 'btn-dev-load-packs',
 'btn-dev-mute-offline', 'btn-dev-notif-check', 'btn-dev-notif-clear', 'btn-dev-notif-test',
 'btn-dev-open-gulp', 'btn-dev-open-hub', 'btn-dev-plans-tab', 'btn-dev-pull-sample',
 'btn-dev-relock', 'btn-dev-reset-blink', 'btn-dev-save-hub', 'btn-dev-self-check',
 'btn-dev-settings-json', 'btn-dev-shutdown', 'btn-dev-sim-blank', 'btn-dev-sim-demo',
 'btn-dev-sims-all', 'btn-dev-sims-copy', 'btn-dev-sql-run', 'btn-dev-sync-overwrite',
 'btn-dev-tax-flash', 'btn-dev-wrapped-force', 'btn-dev-wrapped-restore', 'btn-engage-lockdown',
 'btn-exp-auto-cat-sync', 'btn-exp-auto-loan-pay', 'btn-exp-auto-loan-scan',
 'btn-exp-quick-links', 'btn-exp-smart-detectors', 'btn-export-theme', 'btn-fw-mark-all',
 'btn-fw-reset-all', 'btn-gig-log-now', 'btn-gig-save', 'btn-git-check', 'btn-git-clean',
 'btn-git-install', 'btn-git-recheck', 'btn-install-shell', 'btn-ios-w-copy', 'btn-ios-w-dl',
 'btn-joint-links-refresh', 'btn-joint-mods-all', 'btn-joint-mods-core', 'btn-joint-refresh',
 'btn-launch-full-studio', 'btn-ld-forget-key', 'btn-load-demo', 'btn-ms-add-acc',
 'btn-ms-clear-local-mail', 'btn-ms-clear-ram', 'btn-ms-export-mail', 'btn-ms-lock-all',
 'btn-ms-manage-acc', 'btn-notif-check', 'btn-notif-test', 'btn-open-bug-reporter',
 'btn-open-server-admin-tab', 'btn-order-reset', 'btn-plaid-connect', 'btn-plaid-connect-inv',
 'btn-plaid-manual-token', 'btn-plaid-match-transfers', 'btn-plaid-save-test',
 'btn-plaid-secondary-clear', 'btn-plaid-secondary-test', 'btn-plaid-sync-inv',
 'btn-plaid-sync-now', 'btn-plaid-test', 'btn-plaid-use-proxy-quick', 'btn-priv-clear-mail',
 'btn-priv-open-audit', 'btn-priv-open-community', 'btn-priv-push-sync', 'btn-prot-refresh',
 'btn-refresh-backups', 'btn-reset-custom-layout', 'btn-reset-customize', 'btn-reset-limitless',
 'btn-reset-restart-prompt', 'btn-reset-settings', 'btn-reset-theme', 'btn-restart-server',
 'btn-restore-backup', 'btn-rm-install', 'btn-rm-uninstall', 'btn-run-backup-now',
 'btn-save-limitless', 'btn-save-named-layout', 'btn-save-named-theme', 'btn-sb-hdr-add',
 'btn-sb-hdr-save', 'btn-sb-reset-all', 'btn-sb-save-all', 'btn-sb-sub-shortcuts',
 'btn-set-social-sync', 'btn-settings-clear-suggestions', 'btn-settings-open-community',
 'btn-settings-sync-cals', 'btn-settings-water-presets', 'btn-stor-backup-now',
 'btn-stor-clear-caches', 'btn-stor-clear-garmin', 'btn-stor-clear-log', 'btn-stor-clear-ls',
 'btn-stor-clear-ss', 'btn-stor-del-all-backups', 'btn-stor-del-sample',
 'btn-stor-prune-backups', 'btn-stor-pull-sample', 'btn-stor-refresh', 'btn-stor-sync-refresh',
 'btn-sync-adm-toggle-audit', 'btn-sync-adm-toggle-mail', 'btn-sync-adm-toggle-mobile',
 'btn-sync-adm-upd-check', 'btn-sync-adm-upd-clean', 'btn-sync-adm-upd-cloud',
 'btn-sync-adm-upd-init', 'btn-sync-adm-upd-pull', 'btn-sync-adm-upd-restart',
 'btn-sync-adm-upd-zip', 'btn-sync-admin-refresh', 'btn-sync-backup-regen',
 'btn-sync-change-pass', 'btn-sync-delete-account', 'btn-sync-easy-wizard',
 'btn-sync-email-otp-disable', 'btn-sync-email-otp-enable', 'btn-sync-forget-key',
 'btn-sync-lock', 'btn-sync-logout', 'btn-sync-open-email-reset', 'btn-sync-open-recover',
 'btn-sync-pull', 'btn-sync-push', 'btn-sync-refresh', 'btn-sync-regen-recovery',
 'btn-sync-reset-archive', 'btn-sync-sc-new-tok', 'btn-sync-sc-pull', 'btn-sync-simple-now',
 'btn-sync-simple-unlock', 'btn-sync-simplify-1pw', 'btn-sync-simplify-dismiss',
 'btn-sync-smart', 'btn-sync-switch-mode', 'btn-sync-test', 'btn-sync-totp-disable',
 'btn-sync-totp-setup', 'btn-sync-view-log', 'btn-teller-connect', 'btn-teller-manual-token',
 'btn-teller-match-transfers', 'btn-teller-sync-now', 'btn-teller-test',
 'btn-teller-use-proxy-quick', 'btn-toggle-adv-settings', 'btn-toggle-theme-adv',
 'btn-upload-custom-icon', 'btn-widget-copy-url', 'btn-widget-save-cfg', 'btn-wipe-data',
 'budget-add-form', 'chk-adv-fw-autoprompt', 'chk-auto-update-10m', 'chk-auto-update-main',
 'chk-br-autosync', 'chk-br-enabled', 'chk-br-fab', 'chk-dev-anger-enabled',
 'chk-dev-gulp-enabled', 'chk-dev-hub-sidebar', 'chk-dev-hunter-enabled',
 'chk-fw-autoprompt',
 'chk-plaid-clean-desc', 'chk-plaid-secondary-enabled', 'chk-plaid-sync-e2ee',
 'chk-priv-bcast-en', 'chk-priv-br-en', 'chk-priv-footer', 'chk-priv-mail-cache',
 'chk-priv-mail-imgs', 'chk-priv-srv-alerts', 'chk-simple-auto-bak', 'chk-simple-auto-sync',
 'chk-simple-notif-en', 'chk-simple-ping-en', 'chk-simple-sync-pings', 'chk-sync-auto',
 'chk-theme-sync-enabled', 'chk-update-popup', 'custom-icon-upload-input', 'customize-ui-form',
 'desk-deps-msg', 'desk-region-form', 'desktop-setup-card', 'desktop-setup-msg',
 'desktop-shell-row', 'desktop-shell-state', 'dev-db-output', 'dev-db-table-select',
 'dev-files-output', 'dev-gulp-count-badge', 'dev-hub-add-icon', 'dev-hub-add-label',
 'dev-hub-add-url', 'dev-hub-links', 'dev-hub-url', 'dev-sample-packs-host', 'dev-sims-chips',
 'dev-sims-results', 'dev-sql-input', 'dev-sql-output', 'focus-lvl-input', 'focus-lvl-preview',
 'gig-add-custom-form', 'gig-platforms-list', 'git-install-status', 'gs-settings-card',
 'imp-sec-calendar', 'imp-sec-discgolf', 'imp-sec-finance', 'imp-sec-running', 'imp-sec-stride',
 'inp-bg-image', 'inp-custom-app-icon', 'inp-import-theme', 'inp-save-layout-name',
 'inp-save-theme-name', 'ios-hub-root', 'ios-w-size', 'ios-w-url', 'joint-add-member-form',
 'joint-link-req-form', 'joint-modules-form', 'joint-scope-form', 'joint-scope-kind',
 'joint-scope-mem-wrap', 'joint-scope-module', 'joint-scope-record', 'lbl-card-opacity',
 'lbl-card-radius', 'lbl-font-scale', 'lbl-ly-gap', 'lbl-ly-pad', 'lbl-sidebar-w',
 'lbl-ui-blur', 'ld-confirm-inp', 'ld-custom-pass-wrap', 'ld-preset-all', 'ld-preset-money',
 'ld-remember-engage', 'ld-secret-fb', 'ld-secret-inp', 'ld-secret-meter',
 'lockdown-engage-form', 'lockdown-scopes-form', 'mail-settings-tab-form',
 'notif-settings-form', 'plaid-config-form', 'plaid-direct-cid',
 'plaid-direct-env', 'plaid-direct-sec', 'plaid-proxy-url', 'plaid-secondary-form',
 'plugins-settings-card', 'prot-add-date-wrap', 'prot-add-form', 'prot-add-id-wrap',
 'prot-add-scope', 'prot-add-tbl', 'prot-auto-act', 'prot-auto-shifts', 'prot-auto-tx',
 'prot-rules-form', 'restore-backup-input', 'rng-card-opacity', 'rng-card-radius',
 'rng-font-scale', 'rng-ly-gap', 'rng-ly-pad', 'rng-sidebar-w', 'rng-ui-blur', 'rule-add-form',
 'saved-layouts-list', 'saved-themes-list', 'sb-cust-grid', 'sb-custom-add-form',
 'sb-custom-list', 'sb-hdr-list', 'sb-subtabs-card', 'sel-bg-pattern',
 'sel-border-style', 'sel-br-mode', 'sel-br-pos', 'sel-br-tel', 'sel-card-style',
 'sel-font-family', 'sel-ly-cols', 'sel-max-w', 'sel-plaid-link-slot', 'sel-priv-bcast-titles',
 'sel-priv-br-tel', 'sel-shadow-style', 'sel-simple-focus-lvl', 'sel-ui-border-style',
 'sel-ui-density', 'sel-ui-font', 'settings-form', 'settings-nav-empty', 'settings-nav-search',
 'settings-vault-prefs-form', 'setup-hub-root', 'sg-order-list', 'stor-table-search',
 'sync-adm-quota-mb', 'sync-adm-upd-branch', 'sync-adm-upd-zip-input',
 'sync-admin-settings-form', 'sync-adv-details', 'sync-auth-form', 'sync-backup-upload-form',
 'sync-email-form', 'sync-reg-vault-mode', 'sync-server-form', 'sync-server-url',
 'sync-setup-key-form', 'sync-unlock-form', 'teller-config-form', 'teller-direct-fields',
 'teller-proxy-fields', 'theme-advanced-card', 'txt-custom-css', 'update-dropzone',
 'update-zip-input', 'w-cfg-hide-bal', 'w-cfg-title', 'widget-api-url-txt',
 'widget-fields-form']


class SettingsMapTest(unittest.TestCase):
    def setUp(self):
        self.region = _settings_region(VIEWS)
        grp = self.region[self.region.index("const SETTINGS_GROUPS = ["):self.region.index("SETTINGS_GROUP_DEFAULT_ORDER")]
        self.group_ids = re.findall(r'\["([a-z_]+)", "[^"]+", "[^"]+"\]', grp)
        alias = re.search(r"const SETTINGS_TAB_ALIAS = \{(.*?)\n  \};", VIEWS, re.S).group(1)
        self.alias_ids = set(re.findall(r"^\s*([a-z_]+):", alias, re.M))
        self.alias_targets = set(re.findall(r'tab: "([a-z_]+)"', alias))

    def test_six_sections(self):
        labels = re.findall(r'label: "([^"]+)",\n        items:', self.region)
        self.assertEqual(labels, ["Online & Social", "Appearance", "Layout & Navigation", "Sync & Data", "Apps & Features", "App & System"])

    def test_every_group_item_renders(self):
        for pid in self.group_ids:
            if pid in self.alias_ids:
                continue
            self.assertRegex(self.region, r'tab === "%s"' % pid, "no render branch for settings page " + pid)

    def test_no_duplicate_pages(self):
        self.assertEqual(len(self.group_ids), len(set(self.group_ids)))

    def test_links_point_at_real_pages(self):
        known = set(self.group_ids) | self.alias_ids | self.alias_targets
        # pages reachable without a sidebar entry of their own
        known |= {"developer", "repair", "iphone"}
        texts = [VIEWS, (ROOT / "static" / "app.js").read_text(encoding="utf-8")]
        for t in texts:
            for m in re.finditer(r'data-settings-tab="([a-z_]+)"', t):
                self.assertIn(m.group(1), known, "link to unknown settings page " + m.group(1))
        gs = (ROOT / "static" / "global_search.js").read_text(encoding="utf-8")
        for m in re.finditer(r'settingsTab: "([a-z_]+)"', gs):
            self.assertIn(m.group(1), known, "global search points at unknown settings page " + m.group(1))

    def test_no_control_dropped(self):
        names = set(re.findall(r'\bname="([a-z_0-9]+)"', self.region))
        ids = set(re.findall(r'\bid="([A-Za-z0-9_-]+)"', self.region))
        self.assertEqual(sorted(set(FROZEN_NAMES) - names), [])
        self.assertEqual(sorted(set(FROZEN_IDS) - ids), [])

    def test_phone_sub_pages_exist(self):
        subs = set(re.findall(r'data-more-sub="([a-z_]+)"', MOBILE))
        for sp in subs:
            self.assertRegex(MOBILE, r'if \(sub === "%s"\)' % sp, "phone sub-page without a render branch: " + sp)

    def test_phone_root_has_six_headers(self):
        for h in ["1 · Online &amp; Social", "2 · Appearance", "3 · Layout &amp; Navigation", "4 · Sync &amp; Data", "5 · Apps &amp; Features", "6 · App &amp; System"]:
            self.assertIn(h, MOBILE)

    def test_extras_tab_consolidated_under_general(self):
        # Issue #150: Extras must not appear as its own sidebar tab; stale links alias to General → Extras.
        self.assertNotIn("general_modules", self.group_ids)
        self.assertNotIn("extras", self.group_ids)
        alias_block = re.search(r"const SETTINGS_TAB_ALIAS = \{(.*?)\n  \};", VIEWS, re.S).group(1)
        self.assertRegex(alias_block, r'general_modules:\s*\{\s*tab:\s*"general",\s*sub:\s*"modules"')
        self.assertRegex(alias_block, r'extras:\s*\{\s*tab:\s*"general",\s*sub:\s*"modules"')
        idx_block = re.search(r"const SETTINGS_SEARCH_INDEX = \{(.*?)\n    \};", VIEWS, re.S).group(1)
        self.assertNotIn("general_modules:", idx_block)
        gen_line = re.search(r'^\s+general:\s*\[([^\n]+)\]', idx_block, re.M).group(1)
        for kw in ("extras", "wrapped", "smart forms", "protect manual"):
            self.assertIn(f'"{kw}"', gen_line)
        self.assertIn("SETTINGS_SUB_SEARCH", VIEWS)
        self.assertIn("data-settings-sub-map", VIEWS)
        self.assertIn("_groupIds.has(aid)", VIEWS)  # General stays active when viewing Extras (no orphan alias shadowing it)
        self.assertIn('state.moreSub === "extras"', MOBILE)
        self.assertIn('state.moreSub === "general_modules"', MOBILE)


class SmallScreenSettingsTest(unittest.TestCase):
    """Settings on phones and narrow windows: every desktop-only page is listed and explained, nothing is hidden."""

    def setUp(self):
        grp_src = VIEWS[VIEWS.index("const SETTINGS_GROUPS = ["):VIEWS.index("const SETTINGS_GROUP_DEFAULT_ORDER")]
        self.desktop_ids = set(re.findall(r'\[\s*"([a-z_0-9]+)",\s*"[^"]*",\s*"[^"]*"\s*\]', grp_src))

    def test_phone_desktop_only_list_matches_real_desktop_pages(self):
        a = MOBILE.index("const M_DESKTOP_ONLY = [")
        block = MOBILE[a:MOBILE.index("];", a)]
        ids = re.findall(r'\{ id: "([a-z_]+)"', block)
        self.assertGreaterEqual(len(ids), 10)
        alias = {"sidebar": "sidebar_style"}  # the phone entry id differs from the desktop page id
        for i in ids:
            self.assertIn(alias.get(i, i), self.desktop_ids, f"{i} is not a desktop Settings page")
        # each entry explains itself and says where to find it on the desktop
        self.assertEqual(len(re.findall(r'path: "[^"]+→[^"]+"', block)), len(ids))
        self.assertEqual(len(re.findall(r'why: "', block)), len(ids))

    def test_phone_desktop_only_rows_are_wired(self):
        self.assertIn("[data-m-desk-info]", MOBILE)            # click handler
        self.assertIn("function openDesktopOnlySheet", MOBILE)
        self.assertIn("...M_DESKTOP_ONLY.map(", MOBILE)         # also reachable from Settings search
        self.assertIn("Set up on your computer", MOBILE)

    def test_desktop_notes_point_at_real_pages(self):
        a = VIEWS.index("const SETTINGS_DESK_NOTES = {")
        block = VIEWS[a:VIEWS.index("};", a)]
        keys = re.findall(r'^\s+([a-z_]+): "', block, re.M)
        self.assertGreaterEqual(len(keys), 8)
        for k in keys:
            self.assertIn(k, self.desktop_ids, f"note for unknown page {k}")

    def test_narrow_nav_collapses_but_stays_in_the_dom(self):
        css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
        self.assertIn(".settings-nav:not(.nav-open) > :not(.settings-nav-toggle) { display: none; }", css)
        self.assertIn('id="btn-settings-nav-toggle"', VIEWS)
        # the toggle is hidden on a normal desktop window
        self.assertIn(".settings-nav-toggle { display: none; }", css)

    def test_no_wide_fixed_grid_columns(self):
        """A column minimum wider than a phone pushes a whole grid off-screen; it must be capped with min(..., 100%)."""
        css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
        bad = [m for m in re.findall(r"repeat\(auto-(?:fill|fit), minmax\((\d+)px, 1fr\)\)", css) if int(m) >= 300]
        self.assertEqual(bad, [], "uncapped wide grid columns")


if __name__ == "__main__":
    unittest.main()
