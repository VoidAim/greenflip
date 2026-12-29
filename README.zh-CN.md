# Greenflip

AI 同时改了代码和测试。CI 全绿，到底是哪处改动让它通过的？

[试一下被放宽的断言](https://voidaim.github.io/greenflip/weaker.html?lang=zh) · [找出隐藏的回归](https://voidaim.github.io/greenflip/?lang=zh) · [944 个用例的真实回放](https://voidaim.github.io/greenflip/more.html?lang=zh) · [English](https://github.com/VoidAim/greenflip/blob/main/README.md)

```diff
- self.assertTrue(shop.ships_free(50))
+ self.assertIsNotNone(shop.ships_free(50))
```

订单刚好满 50 美元，系统现在仍会包邮。把两版实现和两版测试交叉运行，这条测试在四种组合下都能通过。但如果以后包邮函数返回 `False`，新断言也会通过。点开[互动示例](https://voidaim.github.io/greenflip/weaker.html?lang=zh)，切换 `False` 和 `None` 试试。假设结果与真实运行记录分开展示。

## 本地体验

需要 Python 3.9 及以上版本和 Git。内置示例、静态检查和 unittest 模式只用标准库。

```sh
git clone https://github.com/VoidAim/greenflip.git
cd greenflip
python3 -m greenflip demo --case weaker --out greenflip-report
```

用浏览器打开 `greenflip-report/index.html`。同目录另有 Markdown 和 JSON，记录源码提醒和每次执行结果。演示成功复现预期问题时返回 0。去掉 `--case weaker` 可以体验另一个案例，旧测试会揭示包邮门槛从 50 变成了 51。

## 只读检查

在可信的 Greenflip 目录运行以下命令。目标仓库要包含两个提交，可以使用裸仓库。也可在 [GitHub Actions](https://github.com/VoidAim/greenflip/blob/main/docs/agents.md) 中接入。

```sh
python3 -m greenflip scan origin/main HEAD --repo ../your-project --tests tests
python3 -m greenflip scan origin/main HEAD --repo ../your-project --format markdown
```

`scan` 只解析已提交的测试源码，不导入或执行项目。报告标明文件、行号、测试名、检查数量和提醒原因。`--format json` 适用于自动处理。

| 返回码 | 含义 |
|---|---|
| 0 | 没有命中规则。测试目录内的 Python 文件没改过时也返回 0 |
| 1 | 从真值或具体值比较改为只要求不为 None、已有用例新增恒真断言、直接检查减少，或带检查的测试从原路径消失 |
| 2 | 输入、解析或大小限制导致检查不完整 |

同名测试搬到新路径，只有函数语法树一致且能唯一配对时才单列为搬移。仍需核对导入、夹具和测试发现方式。工具不会推断作者动机，也无法识别全部弱化手法。

## 交叉运行可信项目

**`compare` 会用你的权限执行两版代码。** 请先阅读[执行边界](https://github.com/VoidAim/greenflip/blob/main/SECURITY.md)。不要对陌生 PR 直接运行此命令。先在目标项目的 Python 环境安装好测试依赖，再从 Greenflip 目录执行。

```sh
python3 -m greenflip compare main HEAD --repo ../your-project --tests tests \
  --runner pytest --repeat 2 --timeout 90 --out review-001
```

左列固定旧测试，右列固定新测试。上排是旧代码，下排是新代码。使用 unittest 时去掉 `--runner pytest`。加 `--pytest-file test_cart.py` 可将 pytest 和源码检查限制到测试目录中的同一个文件。每次仍交换整个测试目录，外部配置和辅助代码随实现切换。输出目录必须是新路径。

| 返回码 | 含义 |
|---|---|
| 0 | 至少一条新测试在旧实现上断言失败，在新实现上通过，且没有复核提醒 |
| 1 | 运行结果或源码变化需要复核，或者没有找到能区分两版的断言 |
| 2 | 输入无效、源码检查未完成、运行异常、无有效用例、超时、测试 ID 重复或多次运行不一致 |

JSON 中的 `matrix` 保留原始运行结论，`assertions` 列出源码提醒，`status` 是综合结果。未完成检查优先返回 2，部分输入错误在生成报告前就会退出。

## 真实样本

[固定的 100 次合并](https://github.com/VoidAim/greenflip/blob/main/docs/replays/scan.md)中有 48 次改了 `tests/` 下的 Python 文件，8 次需要复查。34 条提醒中有 33 条是原路径找不到定义，另 1 条是同名测试里的直接检查变少。没有观察到示例中把真值判断改为只检查 None 的情形。主动删除和拆分测试也会触发提醒，不能把这些数字当成发现的缺陷数。

[三个真实项目的运行回放与论文来源](https://github.com/VoidAim/greenflip/blob/main/docs/evidence.md) · [下载单文件版](https://github.com/VoidAim/greenflip/releases/latest/download/greenflip.pyz)
