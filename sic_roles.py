"""Local-only AgentScope roles for sic-escrow-mcp 0.1.1."""
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
import json,os,shutil,re
import httpx
from agentscope.mcp import MCPClient,StdioMCPConfig
from agentscope.tool import Toolkit

READ = {'sic_config','sic_quote','sic_read_task','sic_list_tasks'}
ACTIONS={'poster': {'sic_post_task','sic_accept','sic_refund','sic_cancel'},'worker': {'sic_claim','sic_submit'},'observer':set()}

def local(uri):
    if not re.fullmatch(r'http://127\.0\.0\.1:[1-9]\d{0,4}',uri):
        raise ValueError("Only a separate loopback Anvil instance is supported")
    if int(uri.rsplit(':',1)[1])>65535:
        raise ValueError('Port out of range')
    return uri

def rpc(url,method,params):
    with httpx.Client(follow_redirects=False,trust_env=False,timeout=12) as c:
        res=c.post(local(url),json={'jsonrpc':'2.0','id':1,'method':method,'params':params})
        res.raise_for_status()
        if 'result' not in res.json():
            raise RuntimeError('Local RPC failed: '+method)
        return res.json()['result']

def check_chain(url):
    if rpc(url,'eth_chainId',[])!='0x7a69':
        raise ValueError('Refusing non-local chain, including Base mainnet')
    if 'anvil' not in rpc(url,'web3_clientVersion',[]).lower():
        raise ValueError('Expected local Anvil')

def clean_env():
    return {k:v for k,v in os.environ.items() if k.upper() in {'PATH','SYSTEMROOT','WINDIR','TEMP','TMP','PATHEXT','COMSPEC','HOME','USERPROFILE','LOCALAPPDATA'}}

def require(ok,why):
    if not ok:
        raise ValueError(why)

class Role:
    def __init__(self,name,permissions,tools):
        self.name=name
        self.allowed=frozenset(permissions)
        self.toolkit=tools

    async def invoke(self,action,**kw):
        if action not in self.allowed:
            raise PermissionError(f'{self.name} cannot call {action}')
        tool=await self.toolkit.get_tool(f'mcp__{self.name}__{action}')
        if tool is None:
            raise LookupError(action)
        response=await tool(**kw)
        try:
            return json.loads(response.content[0].text)
        except (AttributeError,IndexError,TypeError,ValueError):
            raise RuntimeError('Missing or unsuccessful SIC response for '+action) from None

@asynccontextmanager
async def session(role,url,escrow,token,*,writes=False,local_key=None):
    if role not in ACTIONS:
        raise ValueError('Unknown role')
    check_chain(url)
    for address in (escrow,token):
        require(re.fullmatch(r'0x[0-9a-fA-F]{40}',address),'Invalid local address')
        require(rpc(url,'eth_getCode',[address,'latest'])!='0x','Local contract absent')
    active=bool(writes and role!='observer')
    if active and not local_key:
        raise ValueError('Missing ephemeral signer')
    permissions=READ | (ACTIONS[role] if role!='observer' else set())
    env=clean_env()
    env.update(SIC_MAINNET='false',SIC_MCP_MAX_TASK_USDC='1',SIC_RPC_URL=url,
               SIC_ESCROW_ADDRESS=escrow,SIC_USDC_ADDRESS=token,
               SIC_MCP_ALLOW_WRITES='true' if active else 'false')
    if active:env['SIC_PRIVATE_KEY']=local_key
    node=shutil.which('node')
    server=Path(__file__).resolve().parent/'node_modules/sic-escrow-mcp/dist/mcp.js'
    if not server.is_file() or not node:
        raise FileNotFoundError('Install node and sic-escrow-mcp first')
    client=MCPClient(name=role,is_stateful=True,enable_tools=sorted(permissions),
                     mcp_config=StdioMCPConfig(command=node,args=[str(server)],env=env),
                     execution_timeout=40,trust_annotations=False)
    try:
        await client.connect()
        kit=Toolkit()
        for name in sorted(permissions):
            await kit.add_tool(await client.get_tool(name))
        yield Role(role,permissions,kit)
    finally:
        await client.close()
