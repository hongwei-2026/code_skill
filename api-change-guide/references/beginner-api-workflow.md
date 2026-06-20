# 新手写 API 时的默认流程

## 什么时候用本 Skill（而不是 change-test-audit）

| 你的问题 | 用哪个 Skill |
|----------|-------------|
| 改了接口，调用方怎么迁移？ | **api-change-guide**（本 Skill） |
| 测试该怎么写、哪里没覆盖？ | change-test-audit |

## 推荐步骤

1. 改完 `src/api.py` 或路由文件
2. 运行：

```bash
python scripts/beginner_changelog.py src/api.py --open
```

3. 在浏览器打开 `.api-change-guide/migration-guide.html`
4. 先看红色「破坏性」卡片 → 按「怎么改」逐条处理
5. 把 Markdown 变更说明贴进 PR 描述（或运行 expert 命令生成）

## 面板说明

- **破坏性**：删除/重命名/签名变更 — 必须通知调用方
- **兼容新增**：新函数/新路由 — 可选接入
- **HTTP 路由** 筛选：专看前后端联调影响

## 无 git 时

直接指定文件，Skill 会把当前文件与 `--since HEAD` 对比；若无 git，用 fixture 式 `--old-json`/`--new-json` 流水线。
