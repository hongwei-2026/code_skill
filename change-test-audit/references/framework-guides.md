# 测试框架检测指南

## 自动检测顺序

按以下文件存在性检测框架（先匹配先生效）：

| 标志文件 | 框架 | 运行命令 |
|----------|------|----------|
| `vitest.config.ts` / `vitest.config.js` | Vitest | `npx vitest run <file>` |
| `jest.config.js` / `jest.config.ts` | Jest | `npx jest <file>` |
| `package.json` scripts.test | npm test | `npm test -- <file>` |
| `pyproject.toml` [tool.pytest] | pytest | `pytest <file> -v` |
| `pytest.ini` / `setup.cfg` [tool:pytest] | pytest | `pytest <file> -v` |
| `go.mod` | Go test | `go test ./... -run <Pattern>` |
| `pom.xml` | Maven/JUnit | `mvn test -Dtest=<Class>` |
| `build.gradle` / `build.gradle.kts` | Gradle/JUnit | `./gradlew test --tests <Class>` |

## package.json 快速判断

```json
{
  "devDependencies": {
    "vitest": "...",
    "jest": "...",
    "@testing-library/react": "..."
  },
  "scripts": {
    "test": "vitest run"
  }
}
```

- 有 `@testing-library/*` → 组件测试用 RTL 模式
- 有 `supertest` → API 路由测试用 supertest
- 有 `msw` → 优先 MSW mock 网络

## Python 项目结构

```
project/
├── src/mypackage/
├── tests/
│   ├── conftest.py      # 共享 fixture
│   └── test_*.py
└── pyproject.toml
```

- 有 `conftest.py` → 读取并复用 fixture
- 有 `pytest-cov` → 建议报告末尾附 coverage 命令

## 无测试框架时的处理

1. 询问用户偏好的框架
2. 若无法确认，按语言默认：
   - Python → pytest
   - JS/TS → vitest
   - Go → 标准 testing
   - Java → JUnit 5
3. 在报告中说明「建议初始化测试框架」及最小配置步骤

## 测试目录约定

| 项目类型 | 测试位置 |
|----------|----------|
| 与源码同目录 | `foo.ts` + `foo.test.ts` |
| 独立 tests 目录 | `src/foo.ts` → `tests/test_foo.py` |
| Monorepo | 在变更包（package）内找 tests |

检测命令：

```bash
# 找最近测试文件
find . -name "*.test.ts" -o -name "test_*.py" 2>/dev/null | head -20
```

## 覆盖率（可选）

| 框架 | 命令 |
|------|------|
| pytest | `pytest --cov=src --cov-report=term-missing` |
| vitest | `npx vitest run --coverage` |
| jest | `npx jest --coverage` |
| go | `go test -cover ./...` |

仅在用户要求或项目已配置 coverage 时执行。
