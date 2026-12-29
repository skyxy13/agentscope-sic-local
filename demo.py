"""Dry run by default. The only writable target is the Anvil process started here."""
import argparse,asyncio,contextlib,json,os,re,shutil,socket,subprocess,time
from pathlib import Path
from sic_roles import check_chain,clean_env,require,rpc,session

HERE=Path(__file__).resolve().parent
SPEC='Return the sum of 8, 13, and 21 as decimal text.'
EXPECTED='42'

def secret_for(idx):
    # Standard ephemeral Foundry development accounts, derived in memory.
    src="import { mnemonicToAccount } from 'viem/accounts'; const a=mnemonicToAccount('test '.repeat(11)+'junk',{addressIndex:"+str(idx)+"}); process.stdout.write(Buffer.from(a.getHdKey().privateKey).toString('hex'));"
    data=subprocess.check_output(['node','--input-type=module','-e',src],cwd=HERE,env=clean_env(),stderr=subprocess.DEVNULL,text=True,timeout=15)
    require(re.fullmatch('[0-9a-f]{64}',data),'Anvil key derivation failed')
    return '0x'+data

def binary(name):
    exe=name+('.exe' if os.name=='nt' else '')
    tool=HERE/'tools'/exe
    return str(tool) if tool.is_file() else shutil.which(exe) or exe

@contextlib.contextmanager
def deploy():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    url='http://127.0.0.1:'+str(port)
    proc=subprocess.Popen([binary('anvil'),'--silent','--host','127.0.0.1','--port',str(port),'--chain-id','31337'],cwd=HERE,
        env=clean_env(),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(80):
            if proc.poll() is not None: raise RuntimeError('Anvil stopped early')
            try:
                check_chain(url)
                break
            except Exception:
                time.sleep(.1)
        check_chain(url)
        accounts=rpc(url,'eth_accounts',[])
        forge=[binary('forge'),'script','script/DeployLocal.s.sol:DeployLocal','--rpc-url',url,'--broadcast','--non-interactive']
        if (HERE/'tools/solc.exe').exists():
            forge+=['--offline','--use','./tools/solc.exe']
        elif (HERE/'tools/solc').exists():
            forge+=['--offline','--use','./tools/solc']
        env=clean_env()
        env.update(PRIVATE_KEY=secret_for(0),NO_COLOR='1')
        run=subprocess.run(forge,env=env,cwd=HERE,capture_output=True,text=True,timeout=110,encoding='utf8',errors='replace')
        if run.returncode:
            raise RuntimeError('Local deployment failed. Check the pinned Foundry setup.')
        deployed=json.loads((HERE/'broadcast/DeployLocal.s.sol/31337/run-latest.json').read_bytes())
        contract={t['contractName']:t['contractAddress'] for t in deployed['transactions'] if t['transactionType']=='CREATE'}
        yield url,contract['SICEscrow'],contract['MockUSDC'],accounts
    finally:
        proc.terminate()
        try: proc.wait(timeout=6)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()

def snapshot(url,usdc,keys):
    return [int(rpc(url,'eth_call',[{'to':usdc,'data':'0x70a08231'+a[2:].lower().zfill(64)},'latest']),16)for a in keys]

def accept_if_match(url,task,result,worker,poster):
    require(result==EXPECTED,'Reject incorrect answer')
    require(task['statusName']=='Submitted','Unexpected state')
    require(task['worker'].lower()==worker.lower() and task['poster'].lower()==poster.lower(),'Unexpected role')
    require(int(task['amount'])==1_000_000,'Unexpected amount')
    for k,v in [('specHash',SPEC),('resultHash',result)]:
        require(task[k].lower()==rpc(url,'web3_sha3',['0x'+v.encode().hex()]).lower(),'Content mismatch')

async def run(writes=False,*,negative=False):
    with deploy() as (url,escrow,usdc,accounts):
        tracked=[accounts[3],accounts[4],accounts[1],escrow]
        before=snapshot(url,usdc,tracked)
        require(before==[10_000_000_000,0,0,0],'Unexpected starting balances')
        async with session('poster',url,escrow,usdc,writes=writes,local_key=secret_for(3)if writes else None)as poster, session('worker',url,escrow,usdc,writes=writes,local_key=secret_for(4)if writes else None)as worker:
            require('sic_accept' not in worker.allowed and 'sic_submit' not in poster.allowed,'Permission error')
            for agent in [poster,worker]:
                cfg=await agent.invoke('sic_config')
                require(cfg['writesEnabled'] is writes,'Wrong write setting')
            quote=await poster.invoke('sic_quote',amountUsdc='1')
            require(int(quote['fee'])==5000 and int(quote['workerNet'])==995000,'Unexpected fee')
            print('Anvil 31337 | 1,000,000 mock units | fee 5,000 | worker 995,000')
            posted=await poster.invoke('sic_post_task',amountUsdc='1',inSeconds='7200',spec=SPEC)
            if not writes:
                require(posted['dryRun'] is True and before==snapshot(url,usdc,tracked),'Dry run mutated balances')
                print('Dry run only. No task posted. Balances unchanged.')
                return
            tid=str(posted['taskId'])
            async def inspect(state):
                task=await poster.invoke('sic_read_task',taskId=tid)
                require(task['statusName']==state,'Unexpected task status')
                print('Task',tid,state)
                return task
            await inspect('Open')
            await worker.invoke('sic_claim',taskId=tid)
            await inspect('Assigned')
            result='41' if negative else str(sum([8,13,21]))
            await worker.invoke('sic_submit',taskId=tid,result=result)
            submitted=await inspect('Submitted')
            if negative:
                try:
                    accept_if_match(url,submitted,result,tracked[1],tracked[0])
                except ValueError as error:
                    require(str(error)=='Reject incorrect answer','Unexpected rejection')
                    require(snapshot(url,usdc,tracked)[1:]==[0,0,1000000],'Unexpected payment')
                    await inspect('Submitted')
                    print('Wrong answer rejected, no approval or payment.')
                    return
                raise AssertionError('Unexpected acceptance of an incorrect result')
            accept_if_match(url,submitted,result,tracked[1],tracked[0])
            await poster.invoke('sic_accept',taskId=tid)
            await inspect('Accepted')
            delta=[a-b for a,b in zip(snapshot(url,usdc,tracked),before)]
            require(delta==[-1000000,995000,5000,0],'Unexpected balance deltas')
            print('Verified mock deltas: poster -1000000, worker +995000, treasury +5000, escrow 0')

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--write-local',action='store_true')
    cli.add_argument('--wrong-answer',action='store_true')
    args=cli.parse_args()
    if args.wrong_answer and not args.write_local:
        cli.error('--wrong-answer requires --write-local')
    asyncio.run(run(args.write_local,negative=args.wrong_answer))
