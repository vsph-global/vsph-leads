import pytest
from vsph_leads.adaptive_research.preflight import eligible, mock_preflight
from vsph_leads.provider_settings.adapters import ProviderFailure


@pytest.mark.parametrize('provider',['openai','ollama'])
def test_native_mock_preflight(provider):
    result = mock_preflight(provider)
    assert eligible(result, provider, f'fixture-{provider}-v1')
    assert not eligible(result, provider, 'unconfigured-model')
    assert result.structured_output.evidence == result.tool_calling.evidence == 'mocked'


def test_unapproved_provider_rejected():
    with pytest.raises(ProviderFailure):
        mock_preflight('live')
