import json
from types import SimpleNamespace as NS
from unittest.mock import Mock

import pytest
from openai import OpenAI

from modules.ai import ChatClient, create_client, json_object
from modules.extract import extract_claims
from modules.verify import verify_claims

QUOTE = "Shell reduced Scope 1 emissions by about 31% in 2023 compared with 2016."


def reply(*texts, finish="stop"):
    """Each reply streams in two chunks, the way providers send tokens."""
    return [
        [
            NS(choices=[NS(delta=NS(content=t[: len(t) // 2]), finish_reason=None)]),
            NS(choices=[]),
            NS(choices=[NS(delta=NS(content=t[len(t) // 2 :]), finish_reason=finish)]),
        ]
        for t in texts
    ]


def chat_client(*texts, finish="stop"):
    client = ChatClient("nvapi-test", "https://integrate.api.nvidia.com/v1", "meta/test")
    client.client = Mock()
    client.client.chat.completions.create.side_effect = reply(*texts, finish=finish)
    return client


CLAIM = {
    "text": QUOTE,
    "category": "emissions",
    "claim_type": "historical",
    "baseline_year": 2016,
    "target_year": None,
    "reporting_year": 2023,
    "scope": "Scope 1",
    "metric": "scope1",
    "numeric_value": 31,
    "unit": "percent",
    "original_quote": QUOTE,
}


def test_provider_selection():
    assert isinstance(create_client("sk-test"), OpenAI)
    nvidia = create_client("nvapi-test", "NVIDIA (free API key)")
    assert (
        isinstance(nvidia, ChatClient) and nvidia.model == "nvidia/nemotron-3.5-lightning-30b-a3b"
    )
    assert str(nvidia.client.base_url).startswith("https://integrate.api.nvidia.com/v1")
    with pytest.raises(ValueError, match="base URL"):
        create_client("key", "Other OpenAI-compatible")


def test_nvidia_extraction_then_deterministic_check():
    text = "<think>reasoning</think>```json\n" + json.dumps({"claims": [CLAIM]}) + "\n```"
    client = chat_client(text)
    extraction = extract_claims("Shell", QUOTE, client)
    assert extraction.extraction_mode == "live" and len(extraction.claims) == 1
    call = client.client.chat.completions.create.call_args.kwargs
    assert call["model"] == "meta/test" and call["temperature"] == 0 and call["stream"]
    assert "JSON Schema" in call["messages"][0]["content"]
    (verified,), _, _ = verify_claims("Shell", extraction.claims, client)
    # Python, not the model, decides numerical claims.
    assert verified.status == "Supported" and verified.verification_method == "deterministic"


def test_invalid_json_is_retried_then_rejected():
    client = chat_client("not json", json.dumps({"claims": []}))
    assert extract_claims("Shell", QUOTE, client).claims == []
    bad = chat_client("nope", "still nope")
    result = extract_claims("Shell", QUOTE, bad)
    assert result.extraction_mode == "offline" and any(
        "AI extraction" in w for w in result.warnings
    )


def test_truncated_reply_falls_back_to_rules():
    result = extract_claims("Shell", QUOTE, chat_client("{", finish="length"))
    assert result.extraction_mode == "offline" and len(result.claims) == 1


def test_json_object_extraction():
    assert json_object('Here: {"a": {"b": 1}} done') == '{"a": {"b": 1}}'


def ai_claim(quote, text):
    from modules.schemas import Claim

    return Claim(**{**CLAIM, "text": text, "original_quote": quote}, id="C01", company="Shell")


def test_reworded_quote_checked_through_restatement():
    quote = "Scope 1 emissions were roughly 31% lower in 2023 than in 2016."
    (item,), _, _ = verify_claims("Shell", [ai_claim(quote, QUOTE)])
    assert item.status == "Supported" and "AI restatement" in item.reason
    assert item.claim.original_quote == quote


@pytest.mark.parametrize(
    "quote,text",
    [
        # The restatement adds a number the quote never states.
        (
            "Between 2016 and 2023 we halved our Scope 1 emissions.",
            QUOTE.replace("about 31%", "50%"),
        ),
        # The restatement changes the reporting year.
        ("Scope 1 emissions were roughly 31% lower in 2022 than in 2016.", QUOTE),
    ],
)
def test_restatement_cannot_introduce_numbers(quote, text):
    (item,), _, _ = verify_claims("Shell", [ai_claim(quote, text)])
    assert item.status == "Unverifiable"


def test_rule_based_claims_never_use_restatement():
    claim = ai_claim("Scope 1 emissions were roughly 31% lower in 2023 than in 2016.", QUOTE)
    claim.extraction_method = "rule_based"
    (item,), _, _ = verify_claims("Shell", [claim])
    assert item.status == "Unverifiable"
