# Local reproduction on December 29, 2026

Windows, Python 3.12, AgentScope 2.0.13, MCP 2.4.1, Node 24.14.0, sic-escrow-mcp 0.1.1 and Zod 4.6.7. The run used the upstream DeployLocal fixture at revision 834b12def092c0008672f57defca35391e0a1e04. The Windows Python process used a fallback for unresponsive OS platform queries. All assets are disposable mock units on Anvil chain 31337. No live transaction was made.

## python demo.py

    Anvil 31337 | 1,000,000 mock units | fee 5,000 | worker 995,000
    Dry run only. No task posted. Balances unchanged.

## python demo.py --write-local

    Anvil 31337 | 1,000,000 mock units | fee 5,000 | worker 995,000
    Task 1 Open
    Task 1 Assigned
    Task 1 Submitted
    Task 1 Accepted
    Verified mock deltas: poster -1000000, worker +995000, treasury +5000, escrow 0

## python demo.py --write-local --wrong-answer

    Anvil 31337 | 1,000,000 mock units | fee 5,000 | worker 995,000
    Task 1 Open
    Task 1 Assigned
    Task 1 Submitted
    Task 1 Submitted
    Wrong answer rejected, no approval or payment.

## python -m unittest -v test_sic

    test_ambient_keys_removed (test_sic.Boundaries.test_ambient_keys_removed) ... ok
    test_cross_role_denied (test_sic.Boundaries.test_cross_role_denied) ... ok
    test_incorrect_answer_denied (test_sic.Boundaries.test_incorrect_answer_denied) ... ok
    test_mainnet_denied (test_sic.Boundaries.test_mainnet_denied) ... ok
    test_remote_denied (test_sic.Boundaries.test_remote_denied) ... ok
    test_status_must_be_submitted (test_sic.Boundaries.test_status_must_be_submitted) ... ok
    test_wrong_payload_denied (test_sic.Boundaries.test_wrong_payload_denied) ... ok
    
    ----------------------------------------------------------------------
    Ran 7 tests in 0.005s
    
    OK
