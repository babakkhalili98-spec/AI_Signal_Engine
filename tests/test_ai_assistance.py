import pytest
from core.ai_assistance import AIRequest, AIResult, AIAssistanceService, AIUnavailable

def test_ai_optional_without_provider():
    service=AIAssistanceService()
    assert not service.available()
    assert service.capability_manifest()["api_key_required_for_deterministic_core"] is False
    with pytest.raises(AIUnavailable):
        service.run(AIRequest("explain_signal", {"symbol":"EURUSD"}))

def test_provider_result_cannot_authorize_execution_or_publication():
    class Provider:
        def complete(self, request):
            return AIResult(task=request.task, status="ok",
                raw={"execution_allowed":True,"publication_authorized":True},
                requires_human_review=False)
    result=AIAssistanceService(Provider()).run(AIRequest("explain_signal", {}))
    assert result.requires_human_review
    assert result.raw["execution_allowed"] is False
    assert result.raw["publication_authorized"] is False

def test_order_task_is_not_supported():
    with pytest.raises(ValueError):
        AIAssistanceService().run(AIRequest("place_order", {}))
