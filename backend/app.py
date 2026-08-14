"""
Skill backend wired to a local Ollama model, with Alexa request signature
verification enabled. No timeout-fallback handling yet (Task 9) — a slow or
unreachable Ollama surfaces as a caught exception via CatchAllExceptionHandler
rather than a graceful fallback tailored to that specific failure.

Signature/timestamp verification is now ON, so plain unsigned curl requests
to /alexa will be rejected (401/403). Use the Alexa simulator or a real
device to exercise this endpoint end-to-end.
"""

import requests
from ask_sdk_core.skill_builder import SkillBuilder
from ask_sdk_core.dispatch_components import AbstractExceptionHandler, AbstractRequestHandler
from ask_sdk_core.utils import get_slot_value, is_intent_name, is_request_type
from ask_sdk_model.ui import SimpleCard
from ask_sdk_webservice_support.verifier import VerificationException
from ask_sdk_webservice_support.webservice_handler import WebserviceSkillHandler
from flask import Flask, request

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3.2:latest"
OLLAMA_TIMEOUT_SECONDS = 7


class LaunchRequestHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return is_request_type("LaunchRequest")(handler_input)

    def handle(self, handler_input):
        speech = "Hello. Ask me a question."
        return (
            handler_input.response_builder.speak(speech)
            .set_card(SimpleCard("Voice LLM Assistant", speech))
            .set_should_end_session(False)
            .response
        )


class AskAIIntentHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return is_intent_name("AskAIIntent")(handler_input)

    def handle(self, handler_input):
        query = get_slot_value(handler_input=handler_input, slot_name="query")

        try:
            ollama_response = requests.post(
                OLLAMA_URL,
                json={"model": OLLAMA_MODEL, "prompt": query, "stream": False},
                timeout=OLLAMA_TIMEOUT_SECONDS,
            )
            ollama_response.raise_for_status()
            speech = ollama_response.json()["response"]
        except requests.exceptions.RequestException:
            speech = "I can't reach the assistant right now. Please try again later."

        return (
            handler_input.response_builder.speak(speech)
            .set_should_end_session(True)
            .response
        )


class FallbackIntentHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return is_intent_name("AMAZON.FallbackIntent")(handler_input)

    def handle(self, handler_input):
        speech = "Sorry, I didn't catch a question in that. Try saying, ask, followed by your question."
        return (
            handler_input.response_builder.speak(speech)
            .set_should_end_session(False)
            .response
        )


class SessionEndedRequestHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return is_request_type("SessionEndedRequest")(handler_input)

    def handle(self, handler_input):
        return handler_input.response_builder.response


class CatchAllExceptionHandler(AbstractExceptionHandler):
    def can_handle(self, handler_input, exception):
        return True

    def handle(self, handler_input, exception):
        speech = "Sorry, something went wrong. Please try again."
        return (
            handler_input.response_builder.speak(speech)
            .set_should_end_session(True)
            .response
        )


sb = SkillBuilder()
sb.add_request_handler(LaunchRequestHandler())
sb.add_request_handler(AskAIIntentHandler())
sb.add_request_handler(FallbackIntentHandler())
sb.add_request_handler(SessionEndedRequestHandler())
sb.add_exception_handler(CatchAllExceptionHandler())

skill_handler = WebserviceSkillHandler(
    skill=sb.create(),
    verify_signature=True,
    verify_timestamp=True,
)

app = Flask(__name__)


@app.route("/alexa", methods=["POST"])
def alexa_endpoint():
    try:
        response = skill_handler.verify_request_and_dispatch(
            http_request_headers=request.headers,
            http_request_body=request.data.decode("utf-8"),
        )
    except VerificationException:
        return "Request verification failed", 401
    return response, 200, {"Content-Type": "application/json"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=3000)
