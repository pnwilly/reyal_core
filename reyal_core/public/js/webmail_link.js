// A mail icon in the Notifications header, left of the settings gear, that opens the company
// webmail sign-in in a new tab. Both hosts of the panel (sidebar and desktop popover) build their
// header through setup_header_actions, so wrapping it covers both. It is a span like the gear and
// "Mark all as read", because the header styles only spans as icon buttons.
(function () {
	const WEBMAIL_URL = "https://purelymail.com/user/login";
	const Notifications = window.frappe?.ui?.Notifications;
	if (!Notifications || Notifications.prototype._reyal_webmail_link) return;

	const open_webmail = (e) => {
		e.stopImmediatePropagation();
		window.open(WEBMAIL_URL, "_blank", "noopener");
	};

	// Names the user's own address, so they know which mailbox to sign in to.
	const label = () => {
		const email = frappe.boot?.user?.email;
		return email && email.includes("@")
			? __("Open mailbox ({0})", [email])
			: __("Open mailbox");
	};

	const setup_header_actions = Notifications.prototype.setup_header_actions;
	Notifications.prototype._reyal_webmail_link = true;
	Notifications.prototype.setup_header_actions = function (...args) {
		const result = setup_header_actions.apply(this, args);
		const $action = $(
			`<span class="reyal-webmail-link" role="link" tabindex="0">${frappe.utils.icon(
				"mail",
				"sm",
				"",
				"",
				"current-color",
				true
			)}</span>`
		)
			.attr("title", label())
			.attr("aria-label", label())
			.on("click", open_webmail)
			.on("keydown", (e) => {
				if (e.key === "Enter" || e.key === " ") {
					e.preventDefault();
					open_webmail(e);
				}
			});
		const $gear = this.header_actions.find(".notification-settings");
		if ($gear.length) {
			$action.insertBefore($gear);
		} else {
			$action.prependTo(this.header_actions);
		}
		$action.tooltip?.({ delay: { show: 600, hide: 100 }, trigger: "hover" });
		return result;
	};
})();
