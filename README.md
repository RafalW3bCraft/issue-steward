# Issue Steward

Issue Steward suggests one label for a public GitHub issue. A maintainer signs an approval in a Gno realm. A separate worker checks the approved issue, adds that label on GitHub, and posts its observation to the realm. The public review page shows the issue, label, rationale and role addresses. Each proposal keeps the block heights for its creation, the maintainer’s decision and the worker’s receipt. A contributor can inspect that history without a wallet.

## Onyx deployment

[Open the Onyx review page](https://onyx.testnets.gno.land/r/g1v6u8skv7n7l5cwhhs76twys96nx3773fejl2y3/issuesteward) · [Check package approval](https://gpas.onyx.testnets.gno.land/?path=gno.land/r/g1v6u8skv7n7l5cwhhs76twys96nx3773fejl2y3/issuesteward)

Onyx accepted the package at block **1,825,730**. Its transaction hash is `0B368996B391CE480E0E6851646CA6BDD2C73D39A74F1602ABD960672DE385D7`. The realm is live and configured. On [issue #2](https://github.com/RafalW3bCraft/issue-steward/issues/2), the maintainer [rejected proposal 1](https://onyx.testnets.gno.land/r/g1v6u8skv7n7l5cwhhs76twys96nx3773fejl2y3/issuesteward:p/1) at block 1,886,433. Running the worker left the original `help wanted` label in place. The maintainer then [approved proposal 2](https://onyx.testnets.gno.land/r/g1v6u8skv7n7l5cwhhs76twys96nx3773fejl2y3/issuesteward:p/2) at block 1,886,460. The worker added `documentation`, verified both labels on GitHub and recorded its receipt at block 1,886,487. Both proposals use the same issue digest and model suggestion. [Watch the 21-second Onyx receipt walkthrough](media/onyx-walkthrough.mp4).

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
| Ask the agent for a label | `python3 steward.py triage ISSUE_NUMBER` | Proposer signer and a configured model |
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

The ten examples in `evals/issues.json` cover defects, documentation, feature requests, ambiguous reports and embedded instructions. Set `OPENAI_MODEL` and `OPENAI_API_KEY` for hosted inference, or configure a local model as shown below. Then run:

    python3 steward.py evaluate > evaluation.json

The command sends ten short requests to the configured model and prints the model name, match count and expected/actual labels. It needs no GitHub token, realm or signer. Review incorrect predictions and abstentions before choosing a model. The examples are a small acceptance set. Track real maintainer acceptance and rejection separately.

### Use a local model

Start an OpenAI-compatible chat server bound to loopback, with JSON output enabled. Set `OPENAI_MODEL` to its served model name and `STEWARD_LOCAL_MODEL_PORT` to its port. Both `evaluate` and `triage` will send issue text directly to that local server. The local path runs without an API key. Unset the port to return to hosted inference.

We evaluated Qwen2.5-3B-Instruct (Q4_K_M) against the ten predeclared issues. It matched six expected decisions, including both bug reports. It missed all three documentation cases and suggested a bug label for an instruction-only issue. One malformed answer counted as a miss. Maintainers should inspect each proposal before approving. [Case-by-case results](evals/local-model-results.json).

To reproduce the evaluation with Python 3.12, install `llama-cpp-python[server]==0.3.38` in a separate environment. Download the [pinned GGUF model](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/tree/7dabda4d13d513e3e842b20f0d435c732f172cbe) and check its SHA-256 against the results file. Start the server in one terminal and run the evaluation in another.

    python -m llama_cpp.server --model /path/to/qwen2.5-3b-instruct-q4_k_m.gguf --model_alias qwen2.5-3b-instruct --host 127.0.0.1 --port 8000 --n_ctx 4096 --seed 42

    STEWARD_LOCAL_MODEL_PORT=8000 OPENAI_MODEL=qwen2.5-3b-instruct python3 steward.py evaluate

## Verify a release

Install the pinned development tools with `python3 -m pip install -r requirements-dev.txt` in a virtual environment. With the Gno binaries on PATH and GNOROOT set, run `bash scripts/verify.sh`. The script checks compilation, types, lint, signed flows, coverage, source credential patterns and patch whitespace. It exits on the first failure.

For a browser check, install Playwright in your development environment with `python3 -m pip install playwright` and `python3 -m playwright install chromium`, then run `python3 -m examples.browser_check`. Set `CHROMIUM_EXECUTABLE` to use an existing Chromium binary. The check signs local decisions, opens the rendered proposal pages, navigates by keyboard, and tests pagination at phone and desktop widths. It uses a disposable GitHub fixture.

## Configure and deploy on Onyx or mainnet

Create a public GitHub repo, enable Issues, add the labels bug, documentation, and enhancement, and record the numeric repository ID from GitHub. Use a GitHub App installation token or fine-grained token scoped to this repository with Issues write permission. Only the worker command needs the token. Fund the deployer and worker on Onyx. Keep the deployer/maintainer key in recoverable custody. The proposer may share the worker signer for this demo.

    export GITHUB_REPOSITORY=YOUR_NAME/issue-steward REPOSITORY_ID=YOUR_NUMERIC_ID
    export GNO_KEY_HOME=/path/to/maintainer-keyring GNO_KEY=maintainer
    export DEPLOYER_ADDRESS=YOUR_G1_ADDRESS WORKER_ADDRESS=WORKER_G1_ADDRESS
    scripts/deploy-onyx.sh simulate
    scripts/deploy-onyx.sh publish

Save the publication receipt. Check the exact package path before running configuration. This read-only query works while the realm is waiting for activation.

    gnokey query -remote "${GNO_RPC:-https://rpc.onyx.testnets.gno.land:443}" \
      vm/qpkgmeta_json -data "gno.land/r/$DEPLOYER_ADDRESS/issuesteward"

When the status is `inert`, the package is already on-chain. Look up its exact path in [Onyx GPAS](https://gpas.onyx.testnets.gno.land/). If the checker is stale, keep the original transaction receipt and share the path and block with the network support team. Once the query reports `live`, run:

    scripts/deploy-onyx.sh configure

Run simulation first, then retain the transaction hash from each broadcast. The script substitutes the deployer address in the package path, checks the network, sets gas and storage caps, and prompts for the signing password. The configure step is a separate, one-time call restricted to the account that published the realm.

For a funded mainnet release, use the same deployer address as on Onyx. Run `scripts/deploy.sh gnoland-1 simulate`, then `publish` and `configure` with the same network argument. Unset any Onyx-specific `GNO_RPC` override first. The script checks the RPC-reported network and verifies that the selected key controls the address in the permanent realm path. After deploying, set `GNO_CHAIN=gnoland-1`, `GNO_RPC=https://rpc.gno.land:443`, and `GNO_REALM=gno.land/r/YOUR_G1_ADDRESS/issuesteward` for CLI calls. Open the public realm to check its repository and the three role addresses.

## Run the live flow

Set GNO_RPC to https://rpc.onyx.testnets.gno.land:443, GNO_CHAIN to onyx-1 and GNO_REALM to gno.land/r/YOUR_G1_ADDRESS/issuesteward. Each command reads GNO_KEY_HOME and GNO_KEY for the selected role. For interactive signing gnokey prompts on the terminal. Unattended signing can use GNO_PASSWORD_FILE pointing to a regular file owned by the signer’s operating-system user with mode 0600. Use HTTPS for a public RPC and plain HTTP only for loopback development. Keep secrets outside this checkout.

1. **Proposer:** Set the model configuration in the proposer process. Run `python3 steward.py triage ISSUE_NUMBER`. Review the ID returned by Propose. Ambiguous issues may result in abstention.
2. **Maintainer:** Read the rationale on gnoweb at the deployment URL with `:p/ID` appended. Inspect the exact issue and label. Run `python3 steward.py approve ID` or `python3 steward.py reject ID` with the maintainer signer.
3. **Worker:** Set GITHUB_TOKEN in the worker process, switch to the worker keyring, and run `python3 steward.py run ID`. Only an approved proposal can make a write. The worker compares the stable repository and issue IDs, issue content hash, state, and available label. Before adding the label, it simulates the receipt transaction with the worker signer. If the signer cannot record that receipt, execution stops before writing to GitHub. It verifies the label after adding it. An interactive signer may prompt once for simulation and again for the final receipt.
4. **Anyone:** Run `python3 steward.py show ID`, view the gnoweb detail page, and check the linked GitHub issue. Repeat the worker command to verify it leaves a completed proposal alone.

Use one active worker. On a transient HTTP error retry the same proposal after checking the realm. If GitHub already has the label, the worker records that observation. The worker reports what it observed; the realm cannot independently verify GitHub. A change to an issue between the final read and the GitHub write is possible. The public repo's issue text is sent to the configured model when the proposer requests triage.

## References

[Gno starter and testing examples](https://github.com/gnolang/getting-started) · [Gno network settings](https://docs.gno.land/resources/gnoland-networks/) · [GitHub label endpoint](https://docs.github.com/en/rest/issues/labels#add-labels-to-an-issue)
