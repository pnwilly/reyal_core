// Create and Close Company Mailbox buttons on the Employee form. The server decides which one
// applies (reyal_core.mailbox.add_mailbox_actions), so the form only draws what it is told.
frappe.ui.form.on("Employee", {
	refresh(frm) {
		const mailbox = frm.doc.__onload?.company_mailbox;
		if (!mailbox || frm.is_new()) return;

		if (mailbox.can_create) {
			frm.add_custom_button(__("Create Company Mailbox"), () => reyal_create_mailbox(frm), __("Actions"));
		}
		if (mailbox.can_close) {
			frm.add_custom_button(__("Close Company Mailbox"), () => reyal_close_mailbox(frm), __("Actions"));
		}
	},
});

async function reyal_create_mailbox(frm) {
	const { message: proposal } = await frappe.call({
		method: "reyal_core.mailbox.get_mailbox_proposal",
		args: { employee: frm.doc.name },
		freeze: true,
	});

	const dialog = new frappe.ui.Dialog({
		title: __("Create Company Mailbox"),
		fields: [
			{
				fieldname: "address",
				fieldtype: "Data",
				options: "Email",
				label: __("Address"),
				reqd: 1,
				default: proposal.address,
				description: proposal.taken
					? __("{0} is already taken. Choose another address.", [proposal.address])
					: __("First name and last-name initial. You can change it."),
			},
			{
				fieldtype: "HTML",
				options: `<p class="text-muted small">${__(
					"The welcome email goes to {0}. From there the employee sets their own password with Forgot password.",
					[frappe.utils.escape_html(proposal.personal_email)]
				)}</p>`,
			},
		],
		primary_action_label: __("Create"),
		primary_action: async ({ address }) => {
			const { message: created } = await frappe.call({
				method: "reyal_core.mailbox.create_company_mailbox",
				args: { employee: frm.doc.name, address },
				freeze: true,
				freeze_message: __("Creating mailbox..."),
			});
			dialog.hide();
			frappe.show_alert({ message: __("Created {0}", [created]), indicator: "green" });
			frm.reload_doc();
		},
	});
	dialog.show();
}

function reyal_close_mailbox(frm) {
	frappe.confirm(
		__(
			"Forward new mail for {0} to their manager and lock the mailbox? Its existing mail is kept.",
			[frappe.utils.escape_html(frm.doc.company_email)]
		),
		async () => {
			const { message: target } = await frappe.call({
				method: "reyal_core.mailbox.close_company_mailbox",
				args: { employee: frm.doc.name },
				freeze: true,
			});
			frappe.show_alert({ message: __("Mail now forwards to {0}", [target]), indicator: "green" });
			frm.reload_doc();
		}
	);
}
