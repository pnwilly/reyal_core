const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const test = require("node:test");

const source = fs.readFileSync(path.join(__dirname, "../reyal_core/public/js/webmail_link.js"), "utf8");

// A minimal jQuery stand-in: enough to build a link from HTML, read its attributes, and place it.
function make_dollar() {
	const el = (html) => {
		const node = { html, attrs: {}, handlers: {}, parent: null };
		const $node = {
			node,
			length: 1,
			attr(name, value) {
				node.attrs[name] = value;
				return $node;
			},
			on(event, handler) {
				node.handlers[event] = handler;
				return $node;
			},
			insertBefore($target) {
				$target.parent.insert($node, $target.parent.children.indexOf($target));
				return $node;
			},
			prependTo($container) {
				$container.insert($node, 0);
				return $node;
			},
		};
		return $node;
	};
	return el;
}

function make_actions(classes) {
	const actions = {
		children: [],
		insert($node, index) {
			$node.parent = actions;
			actions.children.splice(index, 0, $node);
		},
		find(selector) {
			const css = selector.replace(".", "");
			const match = actions.children.find((child) => child.css === css);
			return match || { length: 0 };
		},
	};
	classes.forEach((css) => actions.children.push({ css, parent: actions, length: 1 }));
	return actions;
}

function load(classes, email) {
	class Notifications {
		setup_header_actions() {
			this.ran = true;
		}
	}
	const opened = [];
	const context = {
		$: make_dollar(),
		__: (text, args) => text.replace("{0}", args?.[0]),
		frappe: {
			ui: { Notifications },
			utils: { icon: () => "<svg></svg>" },
			boot: { user: { email } },
		},
		open: (...args) => opened.push(args),
	};
	context.window = context;
	vm.runInNewContext(source, context);
	const panel = new Notifications();
	panel.header_actions = make_actions(classes);
	panel.setup_header_actions();
	return { panel, context, Notifications, opened };
}

const labels = (panel) => panel.header_actions.children.map((child) => child.css || "webmail");

test("the mail icon sits left of the settings gear", () => {
	const { panel } = load(["notification-settings", "mark-all-read"]);
	assert.equal(panel.ran, true);
	assert.deepEqual(labels(panel), ["webmail", "notification-settings", "mark-all-read"]);
});

test("the mail icon is a span, styled like the gear", () => {
	const { panel } = load(["notification-settings"]);
	const action = panel.header_actions.children[0].node;
	assert.match(action.html, /^<span /);
	assert.match(action.html, /role="link"/);
	assert.match(action.html, /tabindex="0"/);
	assert.equal(action.attrs.title, "Open mailbox");
});

test("the tooltip names the user's own address", () => {
	const { panel } = load(["notification-settings"], "jane.d@company.example");
	const action = panel.header_actions.children[0].node;
	assert.equal(action.attrs.title, "Open mailbox (jane.d@company.example)");
	assert.equal(action.attrs["aria-label"], "Open mailbox (jane.d@company.example)");
});

test("a login without an email address keeps the plain tooltip", () => {
	const { panel } = load(["notification-settings"], "Administrator");
	assert.equal(panel.header_actions.children[0].node.attrs.title, "Open mailbox");
});

test("clicking the mail icon opens the webmail sign-in in a new tab", () => {
	const { panel, opened } = load(["notification-settings"]);
	const action = panel.header_actions.children[0].node;
	let stopped = false;
	action.handlers.click({ stopImmediatePropagation: () => (stopped = true) });
	assert.deepEqual(opened, [["https://purelymail.com/user/login", "_blank", "noopener"]]);
	assert.equal(stopped, true);
});

test("Enter on the focused mail icon opens the webmail sign-in", () => {
	const { panel, opened } = load(["notification-settings"]);
	const action = panel.header_actions.children[0].node;
	const noop = () => {};
	action.handlers.keydown({ key: "Enter", preventDefault: noop, stopImmediatePropagation: noop });
	action.handlers.keydown({ key: "Tab", preventDefault: noop, stopImmediatePropagation: noop });
	assert.equal(opened.length, 1);
});

test("without a gear the mail icon still leads the header", () => {
	const { panel } = load(["mark-all-read"]);
	assert.deepEqual(labels(panel), ["webmail", "mark-all-read"]);
});

test("loading the file twice adds one icon", () => {
	const { panel, context, Notifications } = load(["notification-settings"]);
	vm.runInNewContext(source, context);
	const again = new Notifications();
	again.header_actions = make_actions(["notification-settings"]);
	again.setup_header_actions();
	assert.deepEqual(labels(again), ["webmail", "notification-settings"]);
	assert.equal(labels(panel).filter((label) => label === "webmail").length, 1);
});

test("pages without Notifications load the file without errors", () => {
	const context = { frappe: {} };
	context.window = context;
	vm.runInNewContext(source, context);
});
