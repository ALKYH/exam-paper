# LaTeX 公式书写规范

本文档约束的是本项目 PDF 渲染器可稳定支持的公式子集。渲染器底层使用的是 `matplotlib mathtext` 风格，而不是完整 LaTeX 引擎，所以请尽量按下面的规范书写。

## 1. 定界符

- 行内公式：`$...$` 或 `\(...\)`
- 独立公式：`$$...$$` 或 `\[...\]`
- 同一份题面中尽量统一一种写法，不要混用太多风格

推荐：

```text
已知函数 $f(x)$ 在区间 $[0,1]$ 上单调递增。
```

不推荐：

```text
$已知函数 f(x) 在区间 [0,1] 上单调递增$
```

## 2. 允许的基础写法

优先使用下面这类基础命令：

- 分式：`\frac{a}{b}`
- 根式：`\sqrt{2}`、`\sqrt[n]{x}`
- 上下标：`x^2`、`a_n`
- 三角函数：`\sin x`、`\cos x`、`\tan x`
- 极限与求和：`\lim_{x \to 0}`、`\sum_{k=1}^n`
- 集合与关系：`\in`、`\notin`、`\subseteq`、`\cup`、`\cap`
- 常见关系符：`\leq`、`\geq`、`\neq`
- 方向符号：`\to`、`\leftarrow`、`\leftrightarrow`

推荐写成规范形式：

- `\frac{1}{2}`，不要写成 `\frac12`
- `\sqrt{3}`，不要写成 `\sqrt3`
- `\leq` / `\geq` / `\neq`，不要依赖别名 `\le` / `\ge` / `\ne`

## 3. 可兼容但不推荐的写法

下面这些写法当前会被渲染器自动规范化，但仍建议在题库里直接写成标准形式：

- `\dfrac{a}{b}` -> 建议改为 `\frac{a}{b}`
- `\tfrac{a}{b}` -> 建议改为 `\frac{a}{b}`
- `\left( ... \right)` -> 建议直接写普通括号 `( ... )`
- `\limits` / `\nolimits` -> 建议省略

## 4. 明确不要使用的写法

以下写法超出了当前 PDF 渲染器稳定支持范围，容易导致渲染失败或回退成普通文本：

- 完整 LaTeX 环境：`\begin{aligned}...\end{aligned}`、`\begin{matrix}...\end{matrix}`、`\begin{cases}...\end{cases}`
- 自定义宏：`\newcommand`、`\renewcommand`、`\def`
- 对齐符和公式内换行：`&`、`\\`
- 公式编号/引用：`\tag`、`\label`、`\ref`、`\eqref`
- 颜色和盒子命令：`\textcolor`、`\colorbox`、`\boxed`
- 复杂排版命令：`\overset`、`\underset`、`\substack`、`\operatorname`

如果确实需要多行推导，请拆成多条独立公式或直接写在解析正文中。

## 5. 中文与公式混排

- 中文说明尽量写在公式外
- 公式定界符内只放符号表达式
- 点、线段、区间、坐标、向量名等可以放在公式里
- 完整中文句子不要包进 `$...$`

推荐：

```text
由 $f'(x) \leq 0$ 可知函数单调递减。
点 $A(1,2)$ 在圆 $x^2+y^2=1$ 外。
```

不推荐：

```text
$由 f'(x)\leq 0 可知函数单调递减$
```

## 6. 常见改写示例

推荐：

```text
$\frac{1}{2}$
$\sqrt{2}$
$\lim_{x \to 0} \frac{\sin x}{x}$
$\sum_{k=1}^{n} a_k$
$x^2 + 4\left(y-\frac{1}{2}\right)^2 = 1$  # 最好再去掉 \left \right
```

不推荐：

```text
$\frac12$
$\sqrt2$
$\begin{aligned} a&=b+c \\ d&=e+f \end{aligned}$
$\newcommand{\R}{\mathbb{R}} \R$
```

## 7. 生成前检查建议

在导出 PDF 前，先运行：

```powershell
python scripts/validate_exam_spec.py --spec <你的 YAML>
```

校验器会提示：

- 公式中是否夹带中文
- 是否使用了完整 LaTeX 环境或宏定义
- 是否出现 `\frac12`、`\sqrt2`、`\left...\right` 这类建议规范化的写法

如果是让 AI 直接产题，建议把本规范一并发给 AI，要求它始终输出“mathtext 兼容”的公式。
