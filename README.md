# Issue Steward

Issue Steward suggests one label for a public GitHub issue. A maintainer signs an approval in a Gno realm. A separate worker checks the approved issue, adds that label on GitHub, and posts its observation to the realm. The public review page shows the issue, label, rationale and role addresses. Each proposal keeps the block heights for its creation, the maintainer’s decision and the worker’s receipt. A contributor can inspect that history without a wallet.

## Follow a real issue

[Open demo issue #1](https://github.com/RafalW3bCraft/issue-steward/issues/1). Its timeline shows the original `help wanted` label and the addition of `documentation`. The signed run first rejected a proposal, then approved a new one for the same issue. Only the approval led to a GitHub write. The worker read the issue back, recorded its observation and skipped a repeat execution.

This check used real GitHub data, a connector for the authenticated label call, and separate signer keys on a local Gno node. A fixed label suggestion let us exercise the approval boundary independently of model availability.

[Watch the 30-second local walkthrough](media/issue-steward-local-demo.mp4). The walkthrough uses a local Gno node, a sample issue and a fixed classifier. To reproduce it, follow the setup below.

## Try it locally

After installing the tools below, run **`python3 -m examples.local_demo`**. Watch a pending proposal leave an issue alone, an approval add the suggested label alongside an existing one, and a rejection produce no write. To run the regression suite, use `python3 -m unittest discover -s tests -v`. The suite creates temporary local keys and issues. You can exercise approval, rejection and recovery without a GitHub token, an AI account, or public testnet funds.

## Which command should I use?

| I want to… | Command | Access needed |
|---|---|---|
| See the issue link, reason, requested label, status and content fingerprint | `python3 steward.py review ID` | Read-only RPC |
| Get the same proposal record for a script | `python3 steward.py show ID` | Read-only RPC |
| Ask the agent for a label | `python3 steward.py triage ISSUE_NUMBER` | Proposer signer and OpenAI credentials |
| Allow or decline the proposed change | `python3 steward.py approve ID` or `reject ID` | Maintainer signer |
| Apply an approved change and publish its receipt | `python3 steward.py run ID` | Worker signer and repository-scoped GitHub token |

`ISSUE_NUMBER` comes from the GitHub issue URL. `ID` is the proposal number returned by the realm. Run `review` before signing to check the chain, realm, issue and label.

## Run the signed integration tests

Install Python 3.11+ and the Gno toolchain from the Onyx release used for this build, [v1.8.1-rc.1](https://github.com/gnolang/gno/tree/v1.8.1-rc.1). Point GNOROOT at that checkout. The Python app uses the standard library.

    export GNOROOT=/path/to/gno
    (cd "$GNOROOT" && go install ./gnovm/cmd/gno ./gno.land/cmd/gnokey)
    (cd "$GNOROOT/contribs/gnodev" && go install .)
    export PATH="$(go env GOPATH)/bin:$PATH"
    python3 -m unittest discover -s tests -v

The suite boots a local Gno chain, creates disposable keys, signs real transactions, and uses a local GitHub HTTP fixture and deterministic classifier. Cases include approval, rejection, wrong signer, stale issue, deleted label, preserving an existing label, repeated execution, and recovery after a GitHub write. Live GitHub, model and public testnet results require separate verification.

## Evaluate the model before enabling triage

The ten examples in `evals/issues.json` cover defects, documentation, feature requests, ambiguous reports and embedded instructions. With OPENAI_MODEL and OPENAI_API_KEY configured, run:

    python3 steward.py evaluate > evaluation.json

The command sends ten short requests to the configured model and prints the model name, match count and expected/actual labels. It needs no GitHub token, realm or signer. Review incorrect predictions and abstentions before choosing a model. The examples are a small acceptance set. Track real maintainer acceptance and rejection separately.

## Verify a release

Install the pinned development tools with `python3 -m pip install -r requirements-dev.txt` in a virtual environment. With the Gno binaries on PATH and GNOROOT set, run `bash scripts/verify.sh`. The script checks compilation, types, lint, signed flows, coverage, source credential patterns and patch whitespace. It exits on the first failure.

## Configure and deploy on Onyx

Create a public GitHub repo, enable Issues, add the labels bug, documentation, and enhancement, and record the numeric repository ID from GitHub. Use a GitHub App installation token or fine-grained token scoped to this repository with Issues write permission. Only the worker command needs the token. Fund the deployer and worker on Onyx. Keep the deployer/maintainer key in recoverable custody. The proposer may share the worker signer for this demo.

    export GITHUB_REPOSITORY=YOUR_NAME/issue-steward REPOSITORY_ID=YOUR_NUMERIC_ID
    export GNO_KEY_HOME=/path/to/maintainer-keyring GNO_KEY=maintainer
    export DEPLOYER_ADDRESS=YOUR_G1_ADDRESS WORKER_ADDRESS=WORKER_G1_ADDRESS
    scripts/deploy-onyx.sh simulate
    scripts/deploy-onyx.sh publish
    scripts/deploy-onyx.sh configure

Run each step separately and retain its transaction hash. The script substitutes the deployer address in the package path, checks the network, sets gas and storage caps, and prompts for the signing password. The configure step is a separate, one-time call restricted to the account that published the realm.

## Run the live flow

Set GNO_RPC to https://rpc.onyx.testnets.gno.land:443, GNO_CHAIN to onyx-1 and GNO_REALM to gno.land/r/YOUR_G1_ADDRESS/issuesteward. Each command reads GNO_KEY_HOME and GNO_KEY for the selected role. For interactive signing gnokey prompts on the terminal. Unattended signing can use GNO_PASSWORD_FILE pointing to a regular file owned by the signer’s operating-system user with mode 0600. Use HTTPS for a public RPC and plain HTTP only for loopback development. Keep secrets outside this checkout.

1. **Proposer:** Set OPENAI_MODEL and OPENAI_API_KEY in the proposer process. Run `python3 steward.py triage ISSUE_NUMBER`. Review the ID returned by Propose. Ambiguous issues may result in abstention.
2. **Maintainer:** Read the rationale on gnoweb at the deployment URL with `:p/ID` appended. Inspect the exact issue and label. Run `python3 steward.py approve ID` or `python3 steward.py reject ID` with the maintainer signer.
3. **Worker:** Set GITHUB_TOKEN in the worker process, switch to the worker keyring, and run `python3 steward.py run ID`. Only an approved proposal can make a write. The worker compares the stable repository and issue IDs, issue content hash, state, and available label. Before adding the label, it simulates the receipt transaction with the worker signer. If the signer cannot record that receipt, execution stops before writing to GitHub. It verifies the label after adding it. An interactive signer may prompt once for simulation and again for the final receipt.
4. **Anyone:** Run `python3 steward.py show ID`, view the gnoweb detail page, and check the linked GitHub issue. Repeat the worker command to verify it leaves a completed proposal alone.

Use one active worker. On a transient HTTP error retry the same proposal after checking the realm. If GitHub already has the label, the worker records that observation. The worker reports what it observed; the realm cannot independently verify GitHub. A change to an issue between the final read and the GitHub write is possible. The public repo's issue text is sent to the configured model when the proposer requests triage.

## References

[Gno starter and testing examples](https://github.com/gnolang/getting-started) · [Gno network settings](https://docs.gno.land/resources/gnoland-networks/) · [GitHub label endpoint](https://docs.github.com/en/rest/issues/labels#add-labels-to-an-issue)
