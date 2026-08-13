"""
Task 2 skeleton: minimal Alexa skill backend.

Returns a hardcoded response for the AskAIIntent — no LLM call yet (Task 3),
no request signature verification yet (Task 8). Signature/timestamp
verification is explicitly disabled below so this can be exercised locally
with plain curl requests; do not carry that into later tasks.
"""

from ask_sdk_core.skill_builder import SkillBuilder
from ask_sdk_core.dispatch_components import AbstractRequestHandler
from ask_sdk_core.utils import is_intent_name, is_request_type
from ask_sdk_model.ui import SimpleCard
from ask_sdk_webservice_support.webservice_handler import WebserviceSkillHandler
from flask import Flask, request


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
        # Hardcoded response for now. Task 3 replaces this with a call to Ollama.
        speech = "This is a placeholder answer. The local LLM is not wired up yet."
        return (
            handler_input.response_builder.speak(speech)
            .set_should_end_session(True)
            .response
        )


class SessionEndedRequestHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return is_request_type("SessionEndedRequest")(handler_input)

    def handle(self, handler_input):
        return handler_input.response_builder.response


sb = SkillBuilder()
sb.add_request_handler(LaunchRequestHandler())
sb.add_request_handler(AskAIIntentHandler())
sb.add_request_handler(SessionEndedRequestHandler())

# Signature/timestamp verification disabled for local testing (Task 2 only).
# Task 8 re-enables both before this is exposed to real Alexa traffic.
skill_handler = WebserviceSkillHandler(
    skill=sb.create(),
    verify_signature=False,
    verify_timestamp=False,
)

app = Flask(__name__)


@app.route("/alexa", methods=["POST"])
def alexa_endpoint():
    response = skill_handler.verify_request_and_dispatch(
        http_request_headers=request.headers, http_request_body=request.data
    )
    return response, 200, {"Content-Type": "application/json"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=3000)
