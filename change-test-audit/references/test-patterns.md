# 测试模式模板

按语言/框架生成测试时的参考模板。生成前必须匹配项目已有风格。

## Python (pytest)

```python
import pytest
from module_under_test import function_name


class TestFunctionName:
    def test_happy_path(self):
        result = function_name("valid_input")
        assert result == expected

    def test_raises_on_invalid_input(self):
        with pytest.raises(ValueError, match="expected message"):
            function_name(None)

    @pytest.mark.parametrize("input,expected", [
        ("", []),
        ("a", ["a"]),
    ])
    def test_boundary_values(self, input, expected):
        assert function_name(input) == expected
```

**Fixture 模式**：若项目使用 `conftest.py`，复用已有 fixture 名，不重复定义。

## JavaScript / TypeScript (Jest / Vitest)

```typescript
import { describe, it, expect, vi } from 'vitest';
import { functionName } from './module';

describe('functionName', () => {
  it('should return expected result for valid input', () => {
    expect(functionName('valid')).toBe(expected);
  });

  it('should throw when input is null', () => {
    expect(() => functionName(null)).toThrow(TypeError);
  });

  it('should handle async rejection', async () => {
    await expect(fetchData()).rejects.toThrow('network error');
  });
});
```

**Mock 外部依赖**：

```typescript
vi.mock('./api', () => ({
  fetchUser: vi.fn().mockRejectedValue(new Error('network error')),
}));
```

## Go

```go
func TestFunctionName_HappyPath(t *testing.T) {
    got := FunctionName("valid")
    if got != want {
        t.Errorf("got %v, want %v", got, want)
    }
}

func TestFunctionName_InvalidInput(t *testing.T) {
    _, err := FunctionName("")
    if err == nil {
        t.Error("expected error for empty input")
    }
}

func TestFunctionName_TableDriven(t *testing.T) {
    tests := []struct {
        name  string
        input string
        want  int
    }{
        {"empty", "", 0},
        {"single", "a", 1},
    }
    for _, tt := range tests {
        t.Run(tt.name, func(t *testing.T) {
            if got := len(tt.input); got != tt.want {
                t.Errorf("got %d, want %d", got, tt.want)
            }
        })
    }
}
```

## Java (JUnit 5)

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import static org.junit.jupiter.api.Assertions.*;

class MyClassTest {
    private MyClass subject;

    @BeforeEach
    void setUp() {
        subject = new MyClass();
    }

    @Test
    void shouldReturnExpectedForValidInput() {
        assertEquals(expected, subject.method("valid"));
    }

    @Test
    void shouldThrowForNullInput() {
        assertThrows(IllegalArgumentException.class, () -> subject.method(null));
    }
}
```

## 缺口 → 用例映射速查

| 缺口类型 | 用例策略 |
|----------|----------|
| 边界值 | parametrize / table-driven，覆盖 min/max/empty/null |
| 异常路径 | assert throws / pytest.raises / expect().toThrow |
| 分支覆盖 | 每个 branch 至少 1 case，mock 使 branch 可达 |
| 回归 bug | 先写 failing test 复现，再验证 fix |
| 异步 | async/await + rejects.toThrow 或 pytest async |
| IO 依赖 | mock 外部服务，测 success + failure |
