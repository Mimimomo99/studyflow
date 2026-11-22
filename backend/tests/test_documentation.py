def test_chinese_docs_load_local_assets_without_external_cdn(client):
    response = client.get("/docs")
    assert response.headers["Content-Language"] == "zh-CN"
    assert '<html lang="zh-CN">' in response.text
    assert "学习平台 · 接口操作指南" in response.text
    assert "https://" not in response.text
    for path, mime in [
        ("/docs-assets/chinese.js", "javascript"),
        ("/docs-assets/chinese.css", "text/css"),
        ("/docs-assets/vendor/swagger-ui-bundle.js", "javascript"),
        ("/docs-assets/vendor/swagger-ui.css", "text/css"),
    ]:
        asset = client.get(path)
        assert asset.status_code == 200
        assert mime in asset.headers["Content-Type"]


def test_chinese_metadata_preserves_api_contract_and_json_values(client):
    schema = client.get("/openapi.json").json()
    operation = schema["paths"]["/api/v1/tasks"]["post"]
    assert operation["summary"] == "创建目标、阶段或任务"
    assert operation["tags"] == ["目标与计划"]
    fields = schema["components"]["schemas"]["TaskCreate"]["properties"]
    assert fields["title"]["title"] == "标题"
    assert fields["kind"]["enum"] == ["goal", "phase", "task"]
    assert fields["estimated_seconds"]["type"] == "integer"
    assert "title" in schema["components"]["schemas"]["TaskCreate"]["required"]
    response = client.post("/api/v1/tasks", json={"title": "中文任务", "kind": "task"})
    assert response.status_code == 201
    assert response.json()["status"] == "todo" and response.json()["title"] == "中文任务"


def test_every_api_operation_has_a_chinese_summary(client):
    schema = client.get("/openapi.json").json()
    for path, methods in schema["paths"].items():
        for operation in methods.values():
            assert any("\u4e00" <= char <= "\u9fff" for char in operation["summary"]), path
