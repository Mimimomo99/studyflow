/* Translate documentation controls only; never change editors or returned JSON. */
(() => {
  "use strict";
  const dictionary = new Map(Object.entries({
    "Try it out": "试填参数", "Execute": "执行请求", "Executing...": "正在执行…",
    "Cancel": "取消填写", "Clear": "清空结果", "Reset": "重置", "Close": "关闭",
    "Parameters": "填写参数", "Request body": "请求内容", "Responses": "返回结果说明",
    "Server response": "本次执行结果", "Response body": "返回内容", "Response headers": "返回标头",
    "Request URL": "请求地址", "Curl": "命令行示例", "Code": "状态码", "Details": "详细信息",
    "Description": "说明", "Links": "相关链接", "Name": "参数名称", "Type": "类型",
    "Schema": "数据结构", "Schemas": "数据结构说明", "Example Value": "填写示例",
    "Example": "示例", "Examples": "示例", "Edit Value": "编辑请求内容",
    "Model": "数据模型", "Models": "数据模型", "Download": "下载", "Download file": "下载文件",
    "Copy": "复制", "Copied": "已复制", "Copy path to clipboard": "复制接口地址",
    "Copy to clipboard": "复制内容", "Collapse operation": "收起接口", "Expand operation": "展开接口",
    "Copy code to clipboard": "复制返回内容", "Copy cURL command to clipboard": "复制命令行示例",
    "Collapse all": "全部收起", "Expand all": "全部展开", "Collapse property": "收起字段",
    "Expand property": "展开字段", "No parameters": "此接口无需填写参数。",
    "No links": "无相关链接", "No content": "无返回内容", "No response": "尚无返回结果",
    "Successful Response": "操作成功", "Validation Error": "参数校验失败",
    "Media type": "内容格式", "Media Type": "内容格式", "Response content type": "返回内容格式", "Request content type": "请求内容格式",
    "Controls Accept header.": "选择希望接收的返回格式。", "Controls `Accept` header.": "选择希望接收的返回格式。",
    "Controls Content-Type header.": "选择提交内容的格式。", "Controls `Content-Type` header.": "选择提交内容的格式。",
    "Controls": "此选项设置", "header.": "请求标头。", "Request duration": "请求耗时",
    "required": "必填", "optional": "可选", "Required": "必填", "Optional": "可选",
    "Default value": "默认值", "Available values": "可选值",
    "Loading...": "正在加载…", "Filter by tag": "按模块筛选", "Servers": "服务地址",
    "Select a definition": "选择接口定义", "Add item": "添加一项", "Add string item": "添加文本项",
    "Remove": "移除", "Send empty value": "发送空值", "Show/Hide": "展开或收起",
    "string": "文本", "integer": "整数", "number": "数字", "boolean": "是或否",
    "object": "对象", "array": "列表", "any": "任意类型", "null": "空值",
    "(query)": "（查询参数）", "(path)": "（路径参数）", "(header)": "（请求标头）",
    "Unrecognized response type; displaying content as text.": "返回格式未识别，以下按文本展示。",
    "Undocumented": "其他返回状态", "Error: Failed to fetch": "请求失败，请检查本地服务是否运行。"
  }));
  const skipped = "pre,code,textarea,input,.microlight";
  function translate(value) {
    const text = value.trim();
    const direct = dictionary.get(text);
    if (direct) return value.replace(text, direct);
    for (const [english, chinese] of [
      ["Available values", "可选值"], ["Default value", "默认值"],
      ["Example", "示例"], ["Minimum", "最小值"], ["Maximum", "最大值"]
    ]) {
      if (text.startsWith(english + " :") || text.startsWith(english + ":")) {
        return value.replace(english, chinese);
      }
    }
    return value;
  }
  function localize(root) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    for (const node of nodes) {
      if (!node.parentElement || node.parentElement.closest(skipped)) continue;
      const next = translate(node.nodeValue);
      if (next !== node.nodeValue) node.nodeValue = next;
    }
    for (const element of root.querySelectorAll("[title],[aria-label],[placeholder]")) {
      if (element.closest("pre,code,textarea,.microlight")) continue;
      for (const attribute of ["title", "aria-label", "placeholder"]) {
        const value = element.getAttribute(attribute);
        if (value === null) continue;
        const next = translate(value);
        if (next !== value) element.setAttribute(attribute, next);
      }
    }
  }
  const root = document.getElementById("swagger-ui");
  if (typeof SwaggerUIBundle !== "function") {
    root.innerHTML = '<p class="load-error">文档资源加载失败，请重新运行启动脚本后刷新页面。</p>';
    return;
  }
  let pending = false;
  new MutationObserver(() => {
    if (pending) return;
    pending = true;
    queueMicrotask(() => { pending = false; localize(root); });
  }).observe(root, { subtree: true, childList: true, characterData: true,
    attributes: true, attributeFilter: ["title", "aria-label", "placeholder"] });
  window.ui = SwaggerUIBundle({
    url: "/openapi.json", dom_id: "#swagger-ui", deepLinking: true,
    presets: [SwaggerUIBundle.presets.apis], layout: "BaseLayout", validatorUrl: null,
    defaultModelsExpandDepth: -1, displayRequestDuration: true,
    onComplete: () => localize(root)
  });
})();
