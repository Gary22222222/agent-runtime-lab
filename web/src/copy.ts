export const staticCopy = [
  [
    "Skip to trace explorer",
    "跳转到轨迹浏览器"
  ],
  [
    "Trace explorer",
    "轨迹浏览器"
  ],
  [
    "Evaluation",
    "评估"
  ],
  [
    "Architecture",
    "架构"
  ],
  [
    "Inspectable agent systems",
    "可观测的智能体系统"
  ],
  [
    "Find where an agent run went wrong.",
    "定位智能体运行中的故障。"
  ],
  [
    "Compare executions, inspect tool decisions, and replay the same scenario offline.",
    "对比运行过程、检查工具决策，并离线回放同一场景。"
  ],
  [
    "Explore a trace",
    "浏览轨迹"
  ],
  [
    "Contract checks",
    "契约检查"
  ],
  [
    "Recorded replays",
    "回放样例"
  ],
  [
    "API key for demo",
    "演示所需 API 密钥"
  ],
  [
    "None",
    "无需密钥"
  ],
  [
    "Debug a run",
    "调试运行"
  ],
  [
    "Loading the bundled trace data…",
    "正在加载演示轨迹…"
  ],
  [
    "Measure behavior",
    "度量运行表现"
  ],
  [
    "Execution boundaries",
    "执行边界"
  ],
  [
    "Model",
    "模型"
  ],
  [
    "Suggests a call or returns an answer.",
    "提出工具调用或返回答案。"
  ],
  [
    "Protocol",
    "协议"
  ],
  [
    "Parses one call and validates its shape.",
    "解析单次工具调用并验证格式。"
  ],
  [
    "Policy",
    "策略"
  ],
  [
    "Applies deny rules and checks approval.",
    "应用拒绝规则并检查审批。"
  ],
  [
    "Tools",
    "工具"
  ],
  [
    "Return bounded observations to the session.",
    "向会话返回受限的工具观测。"
  ],
  [
    "State",
    "状态"
  ],
  [
    "Recent messages and the rolling summary serve the model. The append-only trace supports diagnosis. Persistent facts are isolated by memory store.",
    "模型读取近期消息和滚动摘要。追加式轨迹用于诊断，持久事实按记忆存储隔离。"
  ],
  [
    "Replay",
    "回放"
  ],
  [
    "A fixture supplies every model reply and tool result. The runtime still validates the calls and enforces approvals.",
    "固定样例提供每次模型回复和工具结果。运行时仍验证调用并执行审批规则。"
  ],
  [
    "Reproduce locally",
    "在本地复现"
  ],
  [
    "Source and license",
    "源码与许可证"
  ]
];

export const chinese: Record<string, string> = {
  "Recorded tool observation": "已录制的工具观测",
  "No recorded answer": "无录制答案",
  "No events match this filter.": "没有符合筛选条件的事件。",
  "Baseline": "基线",
  "Revision links enabled": "启用修订指针",
  "Recorded execution": "录制运行",
  "Loading trace…": "正在加载轨迹…",
  "This trace has an unsupported format.": "此轨迹的格式不受支持。",
  "Trace unavailable.": "无法读取轨迹。",
  "passed": "通过",
  "failed": "失败",
  "Trace JSON": "轨迹 JSON",
  "Scripted model, synthetic tasks, caching disabled. Timings measure local harness overhead. Live-model results are reported separately once the benchmark is run.": "使用脚本模型和合成任务，关闭缓存。耗时衡量本地运行框架的开销。真实模型评估完成后单独报告。",
  "Scrollable evaluation results": "可滚动的评估结果",
  "Split / mechanism / setting": "数据划分 / 机制 / 配置",
  "Passes": "通过数",
  "Model calls": "模型调用次数",
  "Tool calls": "工具调用次数",
  "Median": "中位耗时",
  "Per-task results and trace downloads": "逐题结果与轨迹下载",
  "Download full evaluation report": "下载完整评估报告",
  "Scenario": "场景",
  "Event type": "事件类型",
  "All events": "全部事件",
  "Model": "模型",
  "Tool": "工具",
  "Approval": "审批",
  "Finish": "结束",
  "Jump to first difference": "跳转到首个差异",
  "Download trace": "下载轨迹",
  "Download related replay": "下载对应回放",
  "Replay the downloaded example": "回放下载的样例",
  "The demo data could not be loaded. Refresh the page to retry.": "无法加载演示数据。请刷新重试。",
  "Policy revision": "政策修订",
  "Tool protocol recovery": "工具协议恢复",
  "Approval denied": "审批被拒绝",
  "Persistent memory": "持久记忆",
  "The same allowance question, evaluated with revision links disabled and enabled.": "对同一个额度问题，比较关闭和启用修订指针的结果。",
  "The runtime rejects a truncated reply and accepts a valid retry.": "运行时拒绝被截断的回复，并接受格式正确的重试。",
  "The user refuses a proposed action. No tool side effect occurs.": "用户拒绝拟议操作，工具没有产生副作用。",
  "The recorded model writes and retrieves a synthetic reference code.": "录制的模型写入并召回一条虚构的参考编号。",
  "620 credits [update].": "620 点额度 [update]。",
  "800 credits [base].": "800 点额度 [base]。",
  "Beacon was found.": "已找到 Beacon。",
  "The request was declined.": "请求已被拒绝。",
  "Current code: LIME-82.": "当前编号：LIME-82。",
  "model": "模型",
  "tool": "工具",
  "approval": "审批",
  "finish": "结束",
  "ok": "成功",
  "invalid": "无效",
  "denied": "已拒绝",
  "done": "已完成"
};
