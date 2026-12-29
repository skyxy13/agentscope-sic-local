# AgentScope and SIC escrow, local proof

An example for [SIC issue 111](https://github.com/siccfo/sic-escrow/issues/111). Two separate AgentScope 2 toolkits drive the published [sic-escrow-mcp](https://www.npmjs.com/package/sic-escrow-mcp) server over independent stdio sessions. No model credentials, external RPC endpoint or funded wallet is needed. The demo runs upstream [DeployLocal](https://github.com/siccfo/sic-escrow/blob/834b12def092c0008672f57defca35391e0a1e04/script/DeployLocal.s.sol) and uses only its mock token. All balances in this demo are local.

## Reproduce

The Node lockfile pins sic-escrow-mcp 0.1.1 and overrides Zod to 4.6.7 throughout. This example uses the published MCP server via stdio. It never needs a real wallet or blockchain funds.

Start in an empty folder holding the example files. Use Python 3.12, Node 24, Foundry 1.11.0 (forge and anvil on PATH) and solc 0.8.26. Work in a fresh Python environment.

- Install the Python requirements with `python -m pip install -r requirements.txt`.
- Install the pinned server and dependencies with `npm ci --ignore-scripts`. It runs the local binary from the published package rather than fetching a new build via `npx -y sic-escrow-mcp` at runtime.
- Fetch the fixed upstream revision and its pinned libraries with `python setup_local.py`. Allow Foundry to obtain solc 0.8.26, or place that compiler in tools/solc (tools/solc.exe on Windows). Pinned Foundry tools in tools/ take precedence over PATH.
- Check the example using `python -m unittest -v test_sic`.

Run the fully local, two-agent workflow with one command after setup.

    python demo.py --write-local

The default command `python demo.py` deploys a throwaway local fixture, quotes one mock USDC and requests a posting preview. It asserts that balances stay unchanged. The two MCP servers have no signing keys unless the local write flag is supplied. The application rejects any RPC other than loopback Anvil on 31337, even when SIC_MAINNET is set.

To exercise the negative path, run `python demo.py --write-local --wrong-answer`. The worker submits an incorrect answer. The poster must leave the task Submitted with 1,000,000 base units still in escrow. The local chain exits at the end of every run.

## Role and accounting checks

The poster and worker have distinct local identities and tool allowlists. These are deterministic calls through AgentScope Toolkits, so no LLM inference is involved. The poster requests a quote and posts an addition problem. The worker claims the task and returns a result. Before acceptance, the poster checks the answer, lifecycle state, amount, both parties and on-chain commitments. An independent balanceOf check reconciles the mock poster, worker, treasury and escrow balances. See [the run log](run.md) for observed results.

This example deliberately uses the well-known development accounts of a disposable Anvil node. Never send real money to them. Do not reuse that development mnemonic or the fixture for any live network. The role lists only limit what this integration exposes. They do not sandbox a compromised runtime.

Upstream references include [SIC](https://github.com/siccfo/sic-escrow), its [live task board](https://siccfo.github.io/sic-escrow/) and [AgentScope](https://github.com/agentscope-ai/agentscope). This AI-assisted local example has no upstream PR or on-chain bounty claim.
