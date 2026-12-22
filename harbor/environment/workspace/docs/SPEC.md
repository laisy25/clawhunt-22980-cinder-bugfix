# Cinder 语言规范（v1.0，权威口径）

本文档是 Cinder 行为的**唯一权威定义**。`docs/BUG_REPORT.md` 描述当前实现与本规范的偏差；除该报告列出的问题外，实现必须与本文档逐条一致。隐藏验收只按本文档判定，不会超出本文档的口径。

## 1. 运行方式与退出码

- 入口：`python -m cinder <script.cinder>`（在仓库根目录执行）。
- 成功：退出码 `0`；`print` 写到 stdout，每行以 `\n` 结尾。
- 编译错误：stderr 输出一行 `Compile error: line <行号>: <消息>`，退出码 `2`。
- 运行时错误（不可被 `try/catch` 捕获）：stderr 输出一行 `Runtime error: <消息>`，退出码 `1`。
- 未捕获的 `throw`：stderr 输出一行 `Uncaught error: <值格式化结果>`，退出码 `1`。
- 出错前已经 `print` 的内容保留在 stdout。错误信息按本文档列出的固定文案输出。
- 用法错误（参数个数不对）输出 `Usage: python -m cinder <script.cinder>`，退出码 `2`；文件读不到输出 `Error: cannot read file '<路径>'`，退出码 `2`。

## 2. 词法

- 空白：空格、Tab、`\r`、`\n`；`//` 到行尾为注释。
- 标识符：`[A-Za-z_][A-Za-z0-9_]*`；关键字：`let fn return if else while break continue throw try catch true false nil`。
- 数字：十进制 `数字+`，可带小数部分 `.数字+`；没有负数字面量（`-` 是一元运算符）、没有指数写法。数字一律是 IEEE-754 双精度浮点数。
- 字符串：单引号或双引号；支持转义 `\n`、`\t`、`\r`、`\\`、`\"`、`\'`；其他转义、未闭合字符串、字符串内换行都是编译错误。
- 标点：`( ) { } [ ] ; , = == != < <= > >= + - * / % ! && ||`。无法识别的字符是编译错误。

## 3. 值与类型

类型：`nil`、`bool`、`number`、`string`、`list`、`function`（用户闭包或内建函数）。

- **真值**：只有 `nil` 与 `false` 为假；其余值（包括 `0`、`0.0`、`""`、空列表、函数）都为真。
- **相等 `==`**：`nil` 与 `nil`、`bool` 与 `bool`、`number` 与 `number`、`string` 与 `string` 按值比较；列表与函数**按引用**比较（同一对象才相等）；类型不同即不等（`true == 1` 为 `false`）。`!=` 取反。
- **大小比较 `< <= > >=`**：两侧都是 number 时按数值；两侧都是 string 时按字典序（Unicode 码点）；否则运行时错误 `operands must be two numbers or two strings`。
- **列表**：`[a, b, ...]` 构造；可变；`push` 追加、`get`/`set` 用 0 起始的非负整数下标；下标越界运行时错误 `list index out of range`。
- **格式化（`str`、`print`、`Uncaught error` 都用它）**：
  - `nil` → `nil`；`true`/`false` → `true`/`false`；
  - 数字：整数值且绝对值 `< 1e15` 时打印十进制整数（`-0.0` 打印 `0`），否则按最短往返十进制表示（如 `0.1 + 0.2` 打印 `0.30000000000000004`，`1e20` 打印 `1e+20`）；
  - 字符串：顶层 `str("a\nb")` / `print("a")` 直接输出原串（`print("a")` 打印 `a`，不带引号，可含换行）；字符串出现在列表内时用双引号包裹并转义 `\\`、`\"`、`\n`、`\t`、`\r`；
  - 列表：`[` + 元素（字符串带引号，其余按本规则递归）+ `, ` + `]`，空列表 `[]`；
  - 用户函数：具名声明 `<fn 名字>`，匿名 `<fn>`；内建函数 `<native 名字>`。
- **`type(x)`**：返回 `"nil"`、`"bool"`、`"number"`、`"string"`、`"list"`、`"function"` 之一。

## 4. 运算符

优先级由高到低：括号/调用/字面量 → 一元 `! -` → `* / %` → `+ -` → `< <= > >=` → `== !=` → `&&` → `||`。全部左结合（一元右结合）。

- `+`：两侧都是 number 时相加；两侧都是 string 时拼接；否则运行时错误 `operands must be two numbers or two strings`。
- `- * /`：两侧必须是 number，否则 `operands must be numbers`；`/` 除数为 0（含 `-0.0`）时 `division by zero`。
- `%`：两侧必须是 number；按 Python 浮点取模语义（`a % b == a - floor(a / b) * b`，结果符号随除数）；除数为 0 时 `division by zero`。
- 一元 `-`：操作数必须是 number，否则 `operand must be a number`。一元 `!`：返回 `!真值`。
- `&&`：先求左值；左值为假则**返回左值**且不求右值；否则求并返回右值。
- `||`：先求左值；左值为真则**返回左值**且不求右值；否则求并返回右值。
- 运算顺序：`+ - * / %` 先左后右；比较、相等、逻辑按通常短路规则。

## 5. 语句、作用域与变量

- `let name = expr;` 或 `let name;`（等价于 `let name = nil;`）。初始化表达式**先求值**，再引入新绑定。
- 顶层（脚本最外层）的 `let`、`fn 名字(...)` 是**全局**变量；函数体与块内的 `let`/`fn` 是**局部**变量。
- 块 `{ ... }` 引入词法作用域；内层可遮蔽外层同名变量；**同一局部作用域内重复声明同名变量**是编译错误 `variable 'x' is already declared in this scope`。全局变量可重复 `let`，后定义覆盖前者。
- 赋值是语句：`name = expr;`。按“最近词法作用域”解析：局部 → 捕获变量（upvalue）→ 全局。给未定义的全局赋值是运行时错误 `undefined variable 'name'`。
- 读取未定义的全局变量是运行时错误 `undefined variable 'name'`。
- 函数体最外层与形参属于同一作用域（形参之间、形参与函数体顶层 `let` 不得同名）。
- `if (cond) stmt [else stmt]`、`while (cond) stmt` 的 `stmt` 不能直接是 `let` 或 `fn` 声明（编译错误 `declaration is not allowed as a bare 'if' body; wrap it in a block`，`while` 同理）；需要时用 `{ ... }` 包起来。
- `break;` / `continue;` 只能出现在 `while` 循环体内（跨函数不算），否则编译错误 `'break' outside of a loop` / `'continue' outside of a loop`。`break` 跳到本层循环之后，`continue` 跳到本层循环条件求值处。
- `return;` / `return expr;`：仅函数体内允许；顶层出现是编译错误 `cannot return from top-level code`。无返回值等价 `return nil;`。
- 函数体执行到末尾等价于 `return nil;`；顶层脚本执行到末尾退出码 0。

## 6. 函数与闭包

- `fn name(a, b) { ... }` 声明函数；`fn(a, b) { ... }` 是匿名函数表达式。形参重名是编译错误 `duplicate parameter name`。
- 函数是一等值，可存入变量、列表、作为参数与返回值；调用 `callee(args...)`。参数个数必须等于形参个数，否则运行时错误 `expected N argument(s), got M`（N 为 1 用单数 `argument`）。
- 调用非函数值：运行时错误 `can only call functions`。
- 递归：`fn` 声明的名字在函数体内可见（顶层函数通过全局名，局部函数通过捕获自身绑定），因此递归可用；匿名函数没有名字，如需递归先用 `let` 绑定再赋值。
- **捕获按引用**：闭包捕获的是变量（栈槽/upvalue），不是值的快照。多个闭包捕获同一变量时共享它：一个闭包修改变量，其他闭包可见；变量仍存活时，对变量的赋值也立即对闭包可见。
- **闭包生命周期**：一个被捕获的局部变量在以下时机关闭（把当前值快照进 upvalue，之后该闭包不再受该栈槽后续复用影响）：
  1. 离开其词法作用域的正常路径：块尾、函数体结束；
  2. `return`（关闭该帧内所有仍打开的捕获）；
  3. `break` / `continue`：从最内层到循环体所在层之间**所有被跳过的作用域**里的捕获都必须先关闭；仍留在作用域内的变量（循环外的变量、外层块尚未离开的变量）保持打开；
  4. 异常展开（见 §7）。
- **关闭顺序**：先复制当前值、再回退栈或弹帧；关闭后的 upvalue 仍支持读取与赋值（修改只影响该闭包持有的值，不再影响原栈槽）。

## 7. 异常

- `throw expr;` 抛出任意值；`try { ... } catch (name) { ... }` 捕获。
- `try` 的处理器**只覆盖 try 块本身**：catch 块内再抛出的异常不会被同一个 catch 捕获，而是继续向外传播。
- 查找处理器：从抛出点所在函数帧开始，按“当前指令位置落在哪个 try 块范围内”选**最内层**（起始位置最靠内）的处理器；若本帧没有，则展开本帧并到调用者帧继续，直到找到处理器；始终找不到 → 未捕获。
- **异常展开时的栈与闭包规则**（本任务的核心口径）：
  1. 若在当前帧找到处理器：栈回退到该 try 语句入口处的栈高度；**只关闭位于该高度之上的捕获**（这些是随 try/其内部块一起被丢弃的局部）；该高度及以下的捕获仍在作用域内，必须保持打开——catch 块及之后继续修改这些变量时，已有闭包必须能看到新值。然后把被抛出的值压栈并进入 catch。
  2. 若当前帧没有处理器：**先关闭该帧内所有仍打开的捕获**（整帧即将被弹出），再弹出帧、丢弃该帧的栈窗口，继续在调用者帧查找。
  3. 展开途中经过的每一帧都按第 2 条处理；嵌套多层调用同样逐帧关闭。
- catch 变量 `name` 的作用域仅限 catch 块（与 catch 块内 `let` 同一局部作用域，故 catch 块内不得再 `let` 同名变量）；闭包可以捕获它，并在 catch 块正常结束、`break`/`continue` 离开 catch、或 catch 内再次抛出时按 §6/§7 关闭。
- catch 块可正常结束、`return`、`break`、`continue`、再次 `throw`。
- **运行时错误不可捕获**：类型错误、参数个数错误、未定义变量、下标越界、除零等直接终止程序（`Runtime error: ...`，退出码 1），即使发生在 `try` 块内也不会进入 `catch`。
- 未捕获的 `throw`：`Uncaught error: <格式化值>`，退出码 1。`throw` 的值可以是任意类型（字符串、数字、布尔、`nil`、列表、函数）。
- 本语言**没有 `finally`**；`try` 后必须跟 `catch`。

## 8. 内建函数

| 名称 | 参数 | 语义与错误 |
| --- | --- | --- |
| `print` | 任意个（含 0 个） | 每个实参按 §3 格式化后以单个空格连接，追加换行写 stdout；返回 `nil` |
| `str` | 1 | 按 §3 格式化返回 string |
| `type` | 1 | 返回类型名 string |
| `len` | 1 | 列表或字符串长度（number）；否则 `len() expects a list or a string` |
| `push` | 2 | `push(list, value)` 追加并返回 `nil`；首参非列表 `push() expects a list as its first argument` |
| `get` | 2 | `get(list, index)` 返回元素；首参非列表 `get() expects a list as its first argument`；下标非整数或非 number `get() expects an integer index`；越界或负数 `list index out of range` |
| `set` | 3 | `set(list, index, value)` 写入并返回 `value`；错误口径同 `get`（函数名前缀换成 `set()`） |

内建函数是全局变量，可被顶层 `let` 覆盖。

## 9. 错误文案速查

| 场景 | 文案 |
| --- | --- |
| 编译错误 | `Compile error: line <L>: <消息>`（退出码 2） |
| 未定义全局（读/写） | `Runtime error: undefined variable '<name>'` |
| 调用非函数 | `Runtime error: can only call functions` |
| 参数个数 | `Runtime error: expected <N> argument(s), got <M>` |
| 算术语义 | `Runtime error: operands must be numbers` |
| `+`/比较类型不符 | `Runtime error: operands must be two numbers or two strings` |
| 一元负号 | `Runtime error: operand must be a number` |
| 除零/模零 | `Runtime error: division by zero` |
| 列表越界 | `Runtime error: list index out of range` |
| 未捕获 throw | `Uncaught error: <值>`（退出码 1） |

## 10. 不在本语言范围内

- 没有 `for`、`do`、`switch`、`class`、模块/导入、`this`、位运算、复合赋值（`+=`）、三目运算符、`finally`、字符串插值、负下标、多行字符串、匿名函数递归名、尾调用优化。
- 没有垃圾回收/内存上限要求；列表与字符串按值不可变、列表可变。
- 没有并发/异步；单线程解释执行，结果确定。
