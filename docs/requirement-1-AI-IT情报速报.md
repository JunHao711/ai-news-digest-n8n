# Requirement: AI/IT 行业情报速报 Agent

## 1. 问题陈述(Problem Statement)

作为一个正在往 AI Engineer 方向转型的技术人员,存在"信息差"的焦虑——AI/IT 行业变化很快,靠自己手动刷多个网站/社群来跟进大事件,效率低且容易漏掉重要信号。需要一个自动化系统,定期(每 3 天一次)从多个信息源收集动态,**用 Agent 的判断力筛出真正重要的事**(而不是简单堆砌标题列表),整理成一条摘要推送。

延伸目标:积累一段时间后,系统能基于近期热点,反向生成"有没有机会做出可盈利内容"的选题建议。

## 2. 设计的技术栈(Tech Stack)

| 组件 | 技术选择 | 说明 |
|---|---|---|
| 自动化编排 | n8n(self-hosted,Docker) | 已有本地部署 |
| 触发 | Schedule Trigger | cron 设为每 3 天一次 |
| 信息源 | Hacker News API(Firebase,免费无需 key)、Reddit API(OAuth,免费非商业用途内 100 QPM)、arXiv API(免费)、官方 RSS(各大 AI 公司 blog) | 刻意避开 NewsAPI/GNews 免费层(禁止生产用途+延迟 12-24h),避免踩 ToS 灰色地带 |
| 抓取 | n8n HTTP Request 节点 | 每个源单独一个节点 |
| 去重 | n8n Code 节点(JavaScript) | 按标题相似度去重合并 |
| 重要性判断 | n8n AI Agent 节点 + Structured Output Parser | 输出 JSON:{score: 1-10, category: string, reason: string} |
| 摘要整合 | n8n AI Agent 节点 | 把筛出来的高分条目整合成一条可读摘要 |
| 推送 | Telegram 或 Pushover 节点 | 看个人偏好 |
| 历史记录 | Google Sheet 或 Supabase | 存每次抓到的条目+打分,供后续自评估用 |

## 3. Basic 需求(MVP)

> 目标:先跑通一条完整链路,证明"定时抓取 → AI 摘要 → 推送"这件事能跑起来。

- [ ] n8n Schedule Trigger,设为每 3 天触发一次
- [ ] 只接一个信息源:**Hacker News API**(最简单,免 key,免审核)
- [ ] 抓取当前 top stories(比如前 20 条)
- [ ] 用一个 AI Agent 节点(不带 structured output,先用自由文本)把这些标题整理成一句话摘要
- [ ] 推送到 Telegram
- [ ] 跑通后手动触发测试几次,确认整个链路不会报错

## 4. 进阶需求(Intermediate)

> 目标:让系统具备"判断力",不只是搬运信息。

- [ ] 增加信息源:Reddit(选 2-3 个相关 subreddit,比如 r/MachineLearning、r/LocalLLaMA)、arXiv(按关键词订阅分类,比如 cs.AI、cs.CL)、2-3 个官方 RSS
- [ ] 加入去重逻辑(Code 节点,按标题相似度合并重复条目)
- [ ] 重要性判断改用 **Structured Output**:让 Agent 给每条打分(1-10)+分类标签+一句话理由
- [ ] 加一个过滤步骤:只保留分数超过门槛(比如 ≥7)的条目才进入摘要阶段
- [ ] 把每次运行的"候选条目+打分结果"写进 Google Sheet/Supabase,留作历史记录
- [ ] 推送内容格式优化:按分类分组显示,而不是一条流水账

## 5. 再进阶需求(Advanced)

> 目标:从"信息过滤器"升级成能主动给建议的系统,同时加入自我评估机制。

- [ ] 新增"选题建议 Subagent":基于本期摘要,生成几个"可能值得做成内容/有盈利潜力"的选题建议(structured output:{idea, reason, 预估受众共鸣度打分})
- [ ] 给选题建议加一层 **Agent-as-Judge**:第二个 Agent 审核第一个 Agent 生成的选题,过滤掉"同质化严重/不现实"的建议,只把审核通过的呈现给你
- [ ] 建立自评估机制:每周手动标记"这段时间真正的大事是什么",跟系统自动筛出来的结果对比,计算 precision/recall,衡量 Agent 的筛选准确率
- [ ] (可选,想碰 LLM/AI Engineering 深度时再做)把"重要性打分"这一步从纯 LLM 判断换成自己写的 Python 评分逻辑(比如用 embedding 相似度跟历史"真大事"样本比对),n8n 用 HTTP Request 节点调用这个自建服务
