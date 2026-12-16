"""Bounded read-only Gemini retries; no real provider traffic."""
import unittest
from unittest.mock import patch,MagicMock
import httpx
from Agents.tool_runtime import GeminiFunctions,AgentFailure

class GeminiRetryTests(unittest.TestCase):
    def call(self,outcomes):
        client=MagicMock();client.__enter__.return_value=client;client.post.side_effect=outcomes
        with patch('Agents.tool_runtime.gemini_key',return_value='synthetic-key'),patch('Agents.tool_runtime.gemini_model',return_value='synthetic-model'),patch('Agents.tool_runtime.pace_provider'),patch('Agents.tool_runtime.httpx.Client',return_value=client):
            try:return GeminiFunctions()('test','rules',[],[],['read'],45)
            finally:self.calls=client.post.call_count
    def response(self,status):
        return httpx.Response(status,request=httpx.Request('POST','https://example.test/model'),json={'candidates':[{'finishReason':'STOP','content':{'role':'model','parts':[{'functionCall':{'name':'read','args':{}}}]}}]})
    def test_transient_provider_status_and_timeout_retry_once(self):
        for first in [self.response(503),self.response(500),httpx.ReadTimeout('synthetic timeout')]:
            with self.subTest(first=type(first).__name__):
                self.assertEqual(self.call([first,self.response(200)])['role'],'model');self.assertEqual(self.calls,2)
    def test_repeated_failure_is_not_fabricated(self):
        with self.assertRaisesRegex(AgentFailure,'GEMINI_TOOL_PROVIDER_ERROR'):self.call([self.response(503),self.response(503)])
        self.assertEqual(self.calls,2)
    def test_auth_and_invalid_requests_are_not_retried(self):
        for status,code in [(403,'GEMINI_AUTH_ERROR'),(400,'GEMINI_TOOL_PROVIDER_ERROR')]:
            with self.subTest(status=status),self.assertRaisesRegex(AgentFailure,code):self.call([self.response(status)])
            self.assertEqual(self.calls,1)

if __name__=='__main__':unittest.main()
