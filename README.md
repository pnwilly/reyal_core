# Reyal

Shared Frappe utilities used by Reyal sites and apps.

## Requirements

| Branch | Frappe | Python |
|---|---|---|
| `v16` (default) | 16.x | 3.14+ |
| `v15` | 15.x | 3.10+ |

This README describes `v16`. Payroll naming needs HRMS and share naming needs ERPNext; everything else needs only Frappe.

## Installation

```bash
bench get-app https://github.com/pnwilly/reyal_core --branch v16
bench --site your.site install-app reyal_core
bench --site your.site migrate
```

Use `--branch v15` on a Frappe v15 bench.

## Features

- **Short display names**: users appear as, for example, `Jane D.` in Desk, email sender names, @mentions and Communication links. Format set in Reyal Settings.
- **Notifications**: delete a row from the Notifications dropdown, after confirming. Opening a notification marks only that one as read. A mail icon left of the settings gear opens the company webmail sign-in in a new tab.
- **Email Communication form**: a saved email reads like a message, with a pinned subject, a sent or received arrow, the sender and recipients (linked Contacts by name), delivery and read chips, and one Linked to line per document type.
- **Inbox actions for Inbox Users**: Close, Reopen, Move to Trash and Mark as Spam work for users who can see an email in their inbox but cannot edit emails. Each changes only that status, and only on emails from the user's own email accounts. Mark as Spam adds the spam rule for the email's own sender.
- **Amended originals** (off by default): a cancelled document that has been amended can be deleted. The amendment keeps its name, and the deleted number is not reused.
- **Company mailboxes** (off by default, needs HRMS): HR creates a Purelymail mailbox from the Employee form and it is closed when the employee leaves. See [Company mailboxes](#company-mailboxes).

## Document naming

Payroll and share documents are named after the period or company they belong to, not the day they are saved.

| Doctype | Naming | Example | Needs |
|---|---|---|---|
| Payroll Entry | `PROL-.ENDYY.ENDMM.#` | `PROL-26101`: first payroll ending October 2026 | HRMS |
| Salary Structure Assignment | `SSA-.FROMYY.FROMMM.#` | `SSA-26071`: first assignment from July 2026 | HRMS |
| Salary Slip | `SS/.employee./.#` | `SS/OCS_E01/1`: employee OCS_E01's first slip | HRMS |
| Share Transfer | `SHT-.DATEYY.DATEMM.#` | `SHT-24071`: first transfer dated July 2024 | ERPNext |
| Shareholder | `SH-.ABBR.-.#` (Series field) | `SH-OCS-1`: first shareholder of the company abbreviated OCS | ERPNext |
| Shareholder folio no. | `FN.##`, set by the first Share Transfer unless one is typed | `FN01`: the site's first folio | ERPNext |
| Delivery Note | `DN-.POSTYY.POSTMM.#`, or `DN-RET-.POSTYY.POSTMM.#` for returns (Series field) | `DN-26111`: first delivery posted in November 2026 | ERPNext |
| Journal Entry | `JE-.POSTYY.POSTMM.##` (Series field) | `JE-240701`: first journal posted in July 2024 | ERPNext |
| Material Request | `RQ-.TRANSYY.TRANSMM.#` (Series field) | `RQ-26111`: first request dated November 2026 | ERPNext |
| Payment Entry | `PMT-.POSTYY.POSTMM.#`, or `TRF-.POSTYY.POSTMM.#` for transfers (Series field) | `PMT-26101`: first payment posted in October 2026 | ERPNext |
| Purchase Invoice | `Bill-.POSTYY.POSTMM.#`, or `Bill-RET-.POSTYY.POSTMM.#` for returns (Series field) | `Bill-26031`: first bill posted in March 2026 | ERPNext |
| Purchase Order | `PO-.TRANSYY.TRANSMM.#` (Series field) | `PO-26111`: first purchase order dated November 2026 | ERPNext |
| Purchase Receipt | `GR-.POSTYY.POSTMM.#`, or `GR-RET-.POSTYY.POSTMM.#` for returns (Series field) | `GR-26111`: first goods receipt posted in November 2026 | ERPNext |
| Quotation | `QTN-.TRANSYY.TRANSMM.#` (Series field) | `QTN-26111`: first quotation dated November 2026 | ERPNext |
| Sales Invoice | `INV-.YY.MM.#`, or `RINV-.YY.MM.#` for returns (Series field), numbered in the order invoices are entered | `RINV-26111`: first return entered in November 2026 | ERPNext |
| Sales Order | `SO-.TRANSYY.TRANSMM.#` (Series field) | `SO-26111`: first sales order dated November 2026 | ERPNext |
| Stock Entry | `ST-.POSTYY.POSTMM.#` for Material Transfers, `MI-.POSTYY.POSTMM.#` for Material Issues, `MR-.POSTYY.POSTMM.#` for Material Receipts, `STM-.POSTYY.POSTMM.#` for Material Transfers for Manufacture, and `SE-.POSTYY.POSTMM.#` for any other purpose (Series field) | `MI-25031`: first material issue posted in March 2025 | ERPNext |
| Stock Reconciliation | `SRE-.POSTYY.POSTMM.##` (Series field) | `SRE-261101`: first reconciliation posted in November 2026 | ERPNext |
| Supplier Quotation | `SQ-.TRANSYY.TRANSMM.#` (Series field) | `SQ-26111`: first supplier quotation dated November 2026 | ERPNext |
| Asset | `.ABBR.-.PURYY.PURMM.#` (Series field) | `OCS-26071`: first asset of the company abbreviated OCS purchased in July 2026 | ERPNext |
| Asset Capitalization | `ASC-.POSTYY.POSTMM.#` (Series field) | `ASC-26071`: first capitalization posted in July 2026 | ERPNext |
| Asset Movement | `ASM-.TRANSYY.TRANSMM.#` | `ASM-26111`: first movement dated November 2026 | ERPNext |
| Asset Repair | `ASR-.FAILYY.FAILMM.#` (Series field) | `ASR-26111`: first repair of a failure in November 2026 | ERPNext |
| Asset Value Adjustment | `AVA-.DATEYY.DATEMM.#` | `AVA-26121`: first adjustment dated December 2026 | ERPNext |
| Additional Salary | `ADS-.PAYYY.PAYMM.#` (Series field) | `ADS-26111`: first additional salary for November 2026 | HRMS |
| Holiday List Assignment | `HLA-.FROMYY.FROMMM.#` (Series field) | `HLA-26011`: first assignment from January 2026 | HRMS |
| Employee Promotion | `SPR-.PROMYY.PROMMM.#` | `SPR-25101`: first promotion effective October 2025 | HRMS |
| Employee Transfer | `STR-.TRFYY.TRFMM.#` | `STR-26121`: first transfer effective December 2026 | HRMS |
| Task | `Task-.YY.#` | `Task-261`: first task created in 2026 | ERPNext |

A saved draft is renamed when its dates move it to another period, for example a payment moved from 31 October to 2 November goes from `PMT-26101` to `PMT-26111`. Documents that link to it, such as an Asset Capitalization to the draft asset it creates, follow the new name, and its comments, attachments, to-dos and version history move with it, and the old number is given back when it was the last one used. Submitted, cancelled and amended documents keep their names. A Payment Entry takes the `TRF-` series when it is an Internal Transfer and `PMT-` otherwise, on insert and when a draft's Payment Type changes. A returned Purchase Invoice, Purchase Receipt or Delivery Note takes its `-RET-` series the same way when Is Return is set. A Sales Invoice takes `RINV-` when it is a return and `INV-` otherwise, whatever series is picked, and is never renamed, so its numbers stay in the order invoices are entered; a saved draft whose Is Return is changed cannot be saved and is recreated instead. A Stock Entry takes its series from the purpose of its Stock Entry Type the same way, so a custom type with the Material Issue purpose is named `MI-`.

Install and migrate set this naming. Where the naming uses the Series field, the field is hidden, since reyal_core picks the series; the document's name shows the result. A new document takes that series even when it carries another, such as an asset duplicated from one named before this naming, so `TL-.YY.MM.##` copied onto an asset purchased in May 2014 still gives `TL-14051`. Other naming series can use the same variables: `ENDYY` and `ENDMM` read End Date, `FROMYY` and `FROMMM` read From Date, `DATEYY` and `DATEMM` read Date, `POSTYY` and `POSTMM` read Posting Date, `TRANSYY` and `TRANSMM` read Transaction Date, `PURYY` and `PURMM` read Purchase Date, `FAILYY` and `FAILMM` read Failure Date, `PAYYY` and `PAYMM` read Payroll Date, `PROMYY` and `PROMMM` read Promotion Date, `TRFYY` and `TRFMM` read Transfer Date, and `ABBR` is the company's abbreviation.

## Settings

In **Reyal Settings**:

| Setting | Values | Default |
|---|---|---|
| Short Display Name Format | First + Last Initial, First + Middle Initial + Last Initial | First + Last Initial |
| Allow Deleting Amended Originals | Off, On | Off |
| Enable Company Mailboxes | Off, On | Off |
| Purelymail API Key | from Purelymail, under Account, API | |
| Mail Domain | the domain new mailboxes are created on, such as `company.example` | |
| Fallback Forwarding Address | where a leaver's mail goes when they have no Reports To manager with a company email | |

## Company mailboxes

With Enable Company Mailboxes on, HR ticks **Gets Company Email** on each Department whose staff get a mailbox.

- **Create Company Mailbox** appears under Actions on an Employee who is Active, in such a department, with no user and no company email, for HR Managers and System Managers. It suggests the first name and last-name initial on the mail domain, such as `jane.d@company.example`, refuses an address that is taken, creates the mailbox, and sets Company Email and Preferred Contact Email. The mailbox's recovery address is the employee's Personal Email, which must be set, and a welcome email there tells them to set their own password with Forgot password. That recovery address cannot reset two-factor sign-in. No password is shown, sent or stored. HR then uses Create User for the ERP login.
- **The recovery address follows Personal Email.** When an active employee's Personal Email changes, a background job points their mailbox's password reset at the new address, adding it before removing the old one. Clearing Personal Email removes the reset method, and an address on the mail domain is skipped because the link would land in the mailbox it unlocks. Only the reset method the ERP created, described as "Personal email", is changed; any other method is left alone. The employee gets a comment either way. Mailboxes made before 0.0.30 get the reset method once when the site migrates.
- **When the employee is set to Left**, a background job forwards new mail for the address to the Reports To manager's company address, or to the fallback address, locks the mailbox with a random password while keeping its mail, removes every password reset method so Forgot password cannot reopen it, and sets Preferred Contact Email to Personal Email so final payslips reach them. Saving never fails because of the mailbox: if Purelymail cannot be reached, the employee gets a comment and a **Close Company Mailbox** button to retry.

## Contributing

Branch workflow and local checks: [CONTRIBUTING.md](CONTRIBUTING.md). Changes: [CHANGELOG.md](CHANGELOG.md).

## License

MIT. See [license.txt](license.txt).
