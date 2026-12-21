import json
import os
import unittest
from unittest.mock import patch

import ai


class FakeResponse:
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def read(self): return json.dumps({"choices":[{"message":{"content":"A hypothesis, supported by [alert-1]."}}]}).encode()


class CopilotProviderTests(unittest.TestCase):
    def test_local_summary_is_evidence_labeled(self):
        with patch.dict(os.environ, {}, clear=True):
            answer, mode = ai.generate("why checkout down", [{"id":"alert-1","text":"Checkout API latency high"}])
        self.assertEqual(mode, "grounded_summary")
        self.assertIn("[alert-1]", answer)
        self.assertIn("does not establish a root cause", answer)

    def test_configured_https_provider_receives_only_retrieved_evidence(self):
        env={"OPSFABRIC_LLM_BASE_URL":"https://llm.example.test/v1","OPSFABRIC_LLM_API_KEY":"test-secret","OPSFABRIC_LLM_MODEL":"test-model"}
        with patch.dict(os.environ,env,clear=True), patch("ai.urllib.request.urlopen",return_value=FakeResponse()) as request:
            answer,mode=ai.generate("why checkout down",[{"id":"alert-1","text":"Checkout API latency high"}])
        self.assertEqual(mode,"llm_grounded")
        self.assertIn("[alert-1]",answer)
        self.assertEqual(request.call_args.args[0].full_url,"https://llm.example.test/v1/chat/completions")

    def test_remote_http_provider_is_not_used(self):
        env={"OPSFABRIC_LLM_BASE_URL":"http://llm.example.test/v1","OPSFABRIC_LLM_API_KEY":"test-secret","OPSFABRIC_LLM_MODEL":"test-model"}
        with patch.dict(os.environ,env,clear=True), patch("ai.urllib.request.urlopen") as request:
            answer,mode=ai.generate("why checkout down",[{"id":"alert-1","text":"Checkout API latency high"}])
        request.assert_not_called()
        self.assertEqual(mode,"grounded_summary")


if __name__ == "__main__":
    unittest.main()
