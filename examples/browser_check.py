"""Exercise the rendered review experience against a disposable, signed local realm."""
import json
import os
import subprocess
import sys
from contextlib import ExitStack

from playwright.sync_api import expect, sync_playwright

import steward
from examples.local_demo import REPO, ROOT, DemoSession, port


def run():
    web_port = port()
    url = f"http://127.0.0.1:{web_port}/r/demo/issuesteward"
    with ExitStack() as stack:
        session = DemoSession(stack, web_port=web_port)
        playwright = stack.enter_context(sync_playwright())
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
        stack.callback(browser.close)
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        main = page.get_by_role("main")
        page.goto(url)
        expect(main.get_by_text("No proposals yet.", exact=False)).to_be_visible()

        def propose():
            session.role("worker")
            steward.triage(session.chain, session.gh, 1, lambda issue: {
                "label": "documentation", "reason": "The setup guide needs an example."
            })

        def cli(command, proposal):
            return subprocess.check_output([sys.executable, str(ROOT / "steward.py"), command, str(proposal)], text=True)

        def decide(proposal, approved):
            session.role("maintainer")
            cli("approve" if approved else "reject", proposal)
            session.role("worker")

        def execute(proposal):
            return steward.execute(session.chain, session.gh, REPO, proposal)

        propose()
        page.reload()
        first = main.get_by_role("link", name="Proposal 1", exact=True)
        # Walk the actual tab order from the start of the document.
        for _ in range(100):
            page.keyboard.press("Tab")
            if first.evaluate("(link) => link === document.activeElement"):
                break
        expect(first).to_be_focused()
        page.keyboard.press("Enter")
        expect(page).to_have_url(url + ":p/1")
        expect(main.get_by_text("Awaiting the maintainer", exact=False)).to_be_visible()
        expect(main.get_by_text("The setup guide needs an example.")).to_be_visible()
        expect(main.get_by_role("link", name="#1", exact=True)).to_have_attribute(
            "href", "https://github.com/demo/issue-steward/issues/1")
        assert "Requested change: add the documentation label" in cli("review", 1)
        assert json.loads(cli("show", 1))["status"] == "pending"
        assert execute(1) == "No action: pending" and session.server.writes == 0
        decide(1, False)
        page.reload()
        expect(main.get_by_text("Declined by the maintainer", exact=False)).to_be_visible()
        assert execute(1) == "No action: rejected" and session.server.writes == 0

        for proposal, outcome, message in (
            (2, "observed", "The worker reported seeing the label"),
            (3, "already_present", "The worker found this label already present"),
            (4, "stale", "The issue or label changed"),
        ):
            propose()
            decide(proposal, True)
            page.goto(url + f":p/{proposal}")
            expect(main.get_by_text("Approved by the maintainer.", exact=False)).to_be_visible()
            if outcome == "stale":
                session.server.issue["body"] = "Changed after approval"
            execute(proposal)
            page.reload()
            expect(main.get_by_text(message, exact=False)).to_be_visible()
            expect(main.get_by_text("Worker receipt at block", exact=False)).to_be_visible()
            assert execute(proposal) == f"No action: {outcome}"
            assert session.server.writes == 1
        assert [v["name"] for v in session.server.issue["labels"]] == ["help wanted", "documentation"]

        for _ in range(17):
            propose()
        for width in (320, 390, 1280):
            page.set_viewport_size({"width": width, "height": 844})
            page.goto(url)
            expect(main.get_by_role("link", name="Proposal 21", exact=True)).to_be_visible()
            main.get_by_role("link", name="Older proposals").click()
            expect(page).to_have_url(url + ":page/1")
            main.get_by_role("link", name="Proposal 1", exact=True).click()
            expect(main.get_by_text("Declined by the maintainer", exact=False)).to_be_visible()
            main.get_by_role("link", name="All proposals").click()
            expect(main.get_by_role("link", name="Proposal 21", exact=True)).to_be_visible()
        for route, message in ((":p/0", "Unknown proposal."), (":page/2", "Unknown page.")):
            page.goto(url + route)
            expect(main.get_by_text(message)).to_be_visible()
        print("Passed all six proposal states, signed decisions, keyboard navigation, "
              "pagination at three widths, invalid routes and exactly one additive fixture write.")


if __name__ == "__main__":
    run()
