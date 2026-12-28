# Greenflip

AI 同时改了实现和测试。新版本通过了，究竟是哪一处改动让它通过的？

[在线交互样例](https://voidaim.github.io/greenflip/) · [真实项目回放](https://voidaim.github.io/greenflip/more.html) · [English](README.md)

演示里的购物车修复了最后一件库存的判断，却让刚好满 50 美元的订单失去包邮。测试输入也从 50 改成了 51。新版本能通过全部启用的测试，旧测试一跑，边界问题就暴露出来了。

## 本地体验

需要 Python 3.9 及以上版本和 Git。内置样例和 unittest 模式无需安装第三方依赖。

```sh
git clone https://github.com/VoidAim/greenflip.git
cd greenflip
python3 -m greenflip demo --out greenflip-report
```

打开 `greenflip-report/index.html`，切换中文，选择一条测试，逐列往下看。左列固定旧测试，右列固定新测试。上排是旧代码，下排是新代码。点“查看汇总”了解整个测试集。目录里另有 Markdown 和带每次执行结果的 JSON 文件。演示命令成功复现预期风险时返回 0。

## 检查自己的项目

**仅运行可信的提交。** 临时目录不能阻止代码读写电脑上的其他内容。请先阅读[执行边界](SECURITY.md)，不要在带密钥的环境运行陌生 PR。先在目标项目的 Python 环境安装好测试依赖，在本仓库目录执行以下命令。

```sh
python3 -m greenflip compare main HEAD --repo ../your-project --tests tests \
  --runner pytest --repeat 2 --timeout 90 --out review-001
```

使用 unittest 时可去掉 `--runner pytest`。只跑 pytest 的一个文件时可加 `--pytest-file test_cart.py`。输出目录须为新路径。只对比已提交的内容，不包含工作区临时改动。

| 返回码 | 如何理解 |
|---|---|
| 0 | 至少一条新测试在旧代码上断言失败，在新代码上通过，且没有其他复查信号 |
| 1 | 旧行为变化、基线或新版本失败、用例消失或跳过、发现规则有变化，或者没有能区分版本的断言 |
| 2 | 输入无效、运行异常、无有效用例、超时、测试 ID 重复或多次运行不一致，无法判断 |

一次只交换一个目录，外部配置和辅助代码随实现版本切换。改名可能被视为消失。测试失败也可能来自有意的需求变更。工具无法从全绿推断每条断言都有用，也无法判定作者动机。

[三个开源项目实测及论文来源](docs/evidence.md) · [下载单文件版本](https://github.com/VoidAim/greenflip/releases/latest)
