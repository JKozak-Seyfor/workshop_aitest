import json
import unittest
from io import BytesIO
from token_demo import DemoError, normalize, run

class Response(BytesIO):
    status = 200

class FakeOpener:
    def open(self, request, timeout):
        self.body = json.loads(request.data)
        self.key = request.get_header("X-make-apikey")
        self.timeout = timeout
        return Response(json.dumps({"provider":"anthropic","model":"test-model",
            "text":"Test odpovědi","usage":{"input_tokens":7,"output_tokens":4,
            "cache_read_input_tokens":20,"cache_creation_input_tokens":2}}).encode())

class TokenDemoTests(unittest.TestCase):
    def test_roundtrip(self):
        opener = FakeOpener()
        result = run("https://hook.eu2.make.com/fiktivni", "test", "claude-sonnet", "Krátký prompt", opener)
        self.assertEqual(opener.body, {"model_key":"claude-sonnet","prompt":"Krátký prompt"})
        self.assertEqual((opener.key,opener.timeout),("test",120))
        self.assertEqual((result["input"],result["output"],result["total"]),(29,4,33))
    def test_openai_already_includes_cache(self):
        result = normalize({"provider":"openai","model":"test","text":"Výsledek",
            "usage":{"input_tokens":100,"output_tokens":40,"input_tokens_details":{"cached_tokens":80},
            "output_tokens_details":{"reasoning_tokens":21}}}, "openai-sol")
        self.assertEqual((result["cache_read"],result["total"]),(80,140))
    def test_missing_counts_not_zero(self):
        with self.assertRaises(DemoError):
            normalize({"provider":"openai","model":"test","text":"x","usage":{}}, "openai-sol")
    def test_wrong_host(self):
        with self.assertRaises(DemoError):
            run("https://example.com/fiktivni", "test", "claude-sonnet", "Text", FakeOpener())

if __name__ == "__main__":
    unittest.main()
