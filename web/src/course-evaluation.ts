const coverage = [
  ["Email priority", "邮件优先级", 25, 1],
  ["Daily digest", "每日摘要", 8, 3],
  ["BM25 retrieval", "BM25 检索", 18, 0],
  ["Multi-hop email QA", "多跳邮件问答", 12, 2],
  ["Tool registry", "工具注册", 44, 0],
  ["Tool protocol", "工具协议", 60, 1],
  ["Bounded agent loop", "有界会话循环", 31, 0],
  ["Cardinal", "Cardinal", 5, 0],
  ["Document search and reading", "文档检索与逐窗阅读", 36, 1],
  ["Terminal", "终端", 9, 1],
  ["Context compaction", "上下文压缩", 6, 1],
  ["Cross-session memory", "跨会话记忆", 7, 1],
  ["Modes, approvals and interjections", "模式、审批与用户插话", 15, 0],
  ["Guardrails", "防护规则", 10, 1],
  ["Simulated users", "模拟用户", 1, 1],
  ["Portfolio extension", "作品集扩展", 7, 0],
] as const;

export function courseEvaluation(chinese: boolean): string {
  const copy = (english: string, simplifiedChinese: string) => chinese ? simplifiedChinese : english;
  const rows = coverage.map(([english, simplifiedChinese, offline, live]) =>
    `<tr><th scope="row">${copy(english, simplifiedChinese)}</th>
    <td>${offline}/${offline}</td><td>${live}</td></tr>`).join("");
  return `<section aria-labelledby="course-evaluation-title">
    <h3 id="course-evaluation-title">${copy("Original coursework tests", "原作业测试")}</h3>
    <p>${copy(
      "Offline rerun on December 1, 2026: 294/294 passed on the private coursework checkout, including 7 portfolio extension tests. The 13 live pytest tests were excluded from this rerun.",
      "2026 年 12 月 1 日在私有课程工作区复测，离线测试通过 294/294，其中 7 项属于作品集扩展。本次复测未运行 13 项标记为 live 的 pytest 测试。",
    )}</p>
    <p>${copy(
      "Historical simulated-user evaluation on November 29, 2026: 20/20 personas passed in the latest full run. An earlier full run that day passed 13/20.",
      "2026 年 11 月 29 日的模拟用户评估中，最近一次完整运行通过 20/20 个角色，同日较早的一次完整运行通过 13/20。",
    )}</p>
    <details><summary>${copy("Coursework coverage by feature", "按功能查看作业测试覆盖")}</summary>
    <div class="table-wrap" tabindex="0" aria-label="${copy("Coursework test coverage", "作业测试覆盖")}"><table>
    <thead><tr><th scope="col">${copy("Feature", "功能")}</th>
    <th scope="col">${copy("Offline passed / run", "离线通过 / 执行")}</th>
    <th scope="col">${copy("Live pytest tests excluded", "本次未运行的 live 测试")}</th></tr></thead>
    <tbody>${rows}</tbody></table></div></details>
    <p class="provenance">${copy(
      "Coursework results are reported as aggregates from the private checkout and its saved evaluation summaries. The scripted benchmark above is reproducible from the public repository.",
      "原作业结果来自私有工作区及其保存的评估汇总。上方的脚本基准可从公开仓库复现。",
    )}</p></section>`;
}
