import asyncio,os,unittest
from unittest.mock import patch
from sic_roles import local,clean_env,check_chain,Role,READ,ACTIONS
from demo import accept_if_match

class Boundaries(unittest.TestCase):
    def test_remote_denied(self):
        for address in ['http://example.org:8545','https://127.0.0.1:443','http://127.0.0.1:70000','http://127.0.0.1:21@other.test','http://127.0.0.1:8080/path']:
            with self.assertRaises(ValueError):local(address)
        self.assertEqual(local('http://127.0.0.1:8545'),'http://127.0.0.1:8545')
    def test_mainnet_denied(self):
        with patch('sic_roles.rpc',return_value=hex(8453)):
            with self.assertRaises(ValueError):check_chain('http://127.0.0.1:8545')
    def test_ambient_keys_removed(self):
        with patch.dict(os.environ,{'PRIVATE_KEY':'fake','SIC_PRIVATE_KEY':'fake','SIC_MAINNET':'true','SIC_MCP_ALLOW_WRITES':'true','NODE_OPTIONS':'fake'}):
            self.assertFalse({'PRIVATE_KEY','SIC_PRIVATE_KEY','SIC_MAINNET','SIC_MCP_ALLOW_WRITES','NODE_OPTIONS'} & set(clean_env()))
    def test_cross_role_denied(self):
        for who,action in [('worker','sic_accept'),('poster','sic_submit'),('observer','sic_claim'),('poster','unexpected_tool')]:
            with self.assertRaises(PermissionError):
                asyncio.run(Role(who,READ | ACTIONS[who],None).invoke(action))
    def test_incorrect_answer_denied(self):
        with self.assertRaisesRegex(ValueError,'incorrect answer'):
            accept_if_match('',{},'41','','')
    def test_status_must_be_submitted(self):
        with self.assertRaisesRegex(ValueError,'Unexpected state'):
            accept_if_match('',{'statusName':'Open'},'42','','')
    def test_wrong_payload_denied(self):
        task={'statusName':'Submitted','worker':'worker','poster':'poster','amount':'1000000',
              'specHash':'spec','resultHash':'bad'}
        with patch('demo.rpc',side_effect=['spec','expected']):
            with self.assertRaisesRegex(ValueError,'Content mismatch'):
                accept_if_match('',task,'42','worker','poster')

if __name__=='__main__':unittest.main()
