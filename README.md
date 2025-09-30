# 作业要求

西安交通大学教育基金会（[http://www.ef.xjtu.edu.cn/](http://www.ef.xjtu.edu.cn/)）的捐赠芳名榜栏目有7000多页70000多条捐赠记录，这些捐赠记录的总捐赠额是多少？捐赠额最多的前100名是哪些个人或单位？每年的捐赠额和捐赠次数是多少？用Python编写程序爬取西安交通大学教育基金会公布的捐赠芳名榜所有记录，对记录进行统计分析，回答上面的问题。  

要求：

1、提交Python程序源代码。

2、优化程序执行时间。

# 思路

手动访问网站[http://www.ef.xjtu.edu.cn/]()，找到信息公开，下拉找见捐赠芳名榜，点开发现有70370条，共7037页，和题目对上了

随便点几页观察网址，发现网址格式均为http://www.ef.xjtu.edu.cn/jzlby.jsp?t=7037&p=【页数】&c=10&urltype=tree.TreeTempUrl&wbtreeid=1023

也就是不同的页有不同的网址

所以思路就是，开多进程吧..............？

但题目又要求找出最多的前100名是哪些个人或单位，并统计捐赠额和捐赠次数

也就是要求进程间通信

娘的事这么多

网络请求一定是最耗时的，7000个网页每页跑一次http请求

而统计的开销非常小

所以考虑并发或者并行

虽然python1.13已经有了No gil，但还是不想用多线程

要么异步协程，要么多进程

那既然要线程间通信太麻烦，就选择用异步协程

顺带一提，手动测试可以发现c=10是每页显示十行，可以通过修改这个值来实现每页更多行

也就是说

http://www.ef.xjtu.edu.cn/jzlby.jsp?t=704&p=1&c=70370&urltype=tree.TreeTempUrl&wbtreeid=1023

这个网址就可以实现1页里面放满所有数据，非常有意思【

我后续会考虑对这两种实现方案进行比较

# 调研

通过F12查看html，不难发现数据的呈现形式是：

/html/body/div[2]/div[2]/div[2]/div[2]/div[1]/div[1]

这行是表头，下一行：

/html/body/div[2]/div[2]/div[2]/div[2]/div[1]/div[2]

到

/html/body/div[2]/div[2]/div[2]/div[2]/div[1]/div[11]

就是我们要的10条数据了，元素如下：

```
<div class="tr2">
        <div class="td1" title="李龙涛">李龙涛</div>
        <div class="td2" title="1">1</div>
        <div class="td3" title="130 爱不停——以爱之名，“益”起行动">130 爱不停——以爱之名，“益”起行动</div>
        <div class="td4" title="2025-09-25">2025-09-25</div>
        <div class="td5" title="微信支付">微信支付</div>
        <div class="td6" title=""> </div>
</div>
```

通过比较得知，td1就是名字，td2就是捐赠值，剩下的数据无关紧要。

所以思路很清晰了

异步，并发发起http请求，然后等待所有异步任务完成后，再处理数据

当然一次性发起7000页，这是极具攻击性的访问行为，应当避免...手动写一个最大并发数+延时给他。

# 代码实现

对Python来说，常用的HTML解析库有不少，由于Google Chrome可以直接获取到Xpath，我就考虑用lxml库的HTML模块

慢慢来，第一步先尝试写一个能爬的虫

```
from lxml import html
import requests

URL = "http://www.ef.xjtu.edu.cn/jzlby.jsp?t=704&p=1&c=10&urltype=tree.TreeTempUrl&wbtreeid=1023"
resp = requests.get(URL)
resp.encoding = 'utf-8'
page = resp.text

tree = html.fromstring(page)
records = tree.xpath("/html/body/div[2]/div[2]/div[2]/div[2]/div[1]/div[position()>=2 and position()<=11]")

for i, row in enumerate(records, start=1):
    text = row.text_content().strip()
    print(f"{i}: {text}")
```

OK，这里已经把10条爬出来了。当然这里写的还是硬编码，需要对URL和records的路径做进一步调整，方能实现多态的爬虫。

下一步，扩充以下代码

1.来一个全局变量countOfLines，表示每一页显示多少行，这个值会替换路径里面的c=10

2.通过总的70370条数据，除以上面那个变量并向上取整，可以算出总共有多少页，记录成countOfPages

3.从0到countOfPages去爬

4.上面那个变量还要影响record里面需要读的数据，也就是/div[position()>=2 and position()<=(countOfLines+1)]
5.爬完了吱一声

```
import math
from lxml import html
import requests

countOfLines = 20
totalRecords = 70370
maxPagesTest = 5
countOfPages = math.ceil(totalRecords / countOfLines)
print(f"总页数: {countOfPages}")
for page in range(1, min(countOfPages, maxPagesTest) + 1):
    url = f"http://www.ef.xjtu.edu.cn/jzlby.jsp?t=704&p={page}&c={countOfLines}&urltype=tree.TreeTempUrl&wbtreeid=1023"
    resp = requests.get(url)
    resp.encoding = 'utf-8'
    tree = html.fromstring(resp.text)
    xpath_expr = f"/html/body/div[2]/div[2]/div[2]/div[2]/div[1]/div[position()>=2 and position()<={countOfLines+1}]"
    records = tree.xpath(xpath_expr)
    print(f"--- 第 {page} 页 ---")
    for i, r in enumerate(records, start=1):
        text = r.text_content().strip()
        print(f"{i}: {text}")
print("爬取完成")
```

简单测试一下 嗯 没啥问题

不急引入并发和统计，试一下能不能精确抓到名字、金额、时间

通过HTML可以精确读出每一行，直接读

```
    for i, recordDiv in enumerate(pageRecords, start=1):
        name = recordDiv.xpath("./div[1]/@title")[0].strip()
        amountText = recordDiv.xpath("./div[2]/@title")[0].strip()
        amount = float(amountText)
        dateText = recordDiv.xpath("./div[4]/@title")[0].strip()  # 形如 "2025-09-25"
        year = dateText.split("-")[0]
        print(f"{i}: {name} -> {amount} on {year}")
```

下一步引入全局变量负责统计

```
from collections import defaultdict
donationByName = defaultdict(float)  # 每个个人/单位的捐赠总额
yearlyAmount = defaultdict(float)    # 每年的捐赠总额
yearlyCount = defaultdict(int)       # 每年的捐赠次数
totalAmount = 0.0                    # 全部捐赠额
```

然后在for循环里添加

```
        donationByName[name] += amount
        yearlyAmount[year] += amount
        yearlyCount[year] += 1
        totalAmount += amount
```

这里跑了一下发现捐赠有100个记录，但是前100名其实只有91个人（基于Dictionary的去重），所以其实有的人是重复捐款的。这里就只能全部算完再来统计了，单纯从记录里挑出最大前100条显然就是错的了。

下一步运用pycharm的重构功能进行方法提取，对一些代码进行封装，让整体的逻辑更清晰

【我才学到py的命名规范PEP 8是这样的，不敢乱取名字了

然后引入异步协程，并发抓取，所以我们调用aiohttp这个库，他不会阻塞，是一个异步 HTTP 客户端库

```
import math
import asyncio
from collections import defaultdict

import aiohttp
from lxml import html

countOfLines = 20
totalRecords = 70370
maxPagesTest = 5
countOfPages = math.ceil(totalRecords / countOfLines)

donationByName = defaultdict(float)  # 每个个人/单位的捐赠总额
yearlyAmount = defaultdict(float)    # 每年的捐赠总额
yearlyCount = defaultdict(int)       # 每年的捐赠次数
totalAmount = 0.0                    # 全部捐赠额

semaphore = asyncio.Semaphore(10)  # 限制并发量（比如 10 个）


async def fetch_page(session, page):
    """抓取并解析一页"""
    global totalAmount
    url = f"http://www.ef.xjtu.edu.cn/jzlby.jsp?t=704&p={page}&c={countOfLines}&urltype=tree.TreeTempUrl&wbtreeid=1023"
    async with semaphore:  # 控制并发
        async with session.get(url) as resp:
            text = await resp.text(encoding="utf-8")
            tree = html.fromstring(text)
            pageRecords = tree.xpath(f"/html/body/div[2]/div[2]/div[2]/div[2]/div[1]/div[position()>=2 and position()<={countOfLines + 1}]")

            for recordDiv in pageRecords:
                name = recordDiv.xpath("./div[1]/@title")[0].strip()
                amountText = recordDiv.xpath("./div[2]/@title")[0].strip()
                dateText = recordDiv.xpath("./div[4]/@title")[0].strip()
                year = dateText.split("-")[0]
                amount = float(amountText)

                donationByName[name] += amount
                yearlyAmount[year] += amount
                yearlyCount[year] += 1
                totalAmount += amount


async def main():
    timeout = aiohttp.ClientTimeout(total=100)
    async with aiohttp.ClientSession(timeout = timeout) as session:
        tasks = [fetch_page(session, page) for page in range(1, min(countOfPages, maxPagesTest) + 1)]
        await asyncio.gather(*tasks)


def display_statistics():
    print(f"总捐赠额: {totalAmount:.2f} 元")
    display_yearly_datas()
    display_top100()


def display_yearly_datas():
    print("\n每年的捐赠统计：")
    for year in sorted(yearlyAmount.keys()):
        print(f"{year}: {yearlyCount[year]} 次, {yearlyAmount[year]:.2f} 元")


def display_top100():
    print("\n捐赠额最多的前100名：")
    top100 = sorted(donationByName.items(), key=lambda x: x[1], reverse=True)[:100]
    for rank, (name, amount) in enumerate(top100, start=1):
        print(f"{rank}. {name} -> {amount:.2f} 元")


if __name__ == "__main__":
    asyncio.run(main())
    display_statistics()
```

跑了好几下发现丢数据情况非常严重，检查了一下也不是异步的调度问题，不知道是不是被限流了。引入以下代码：

```
                    if not pageRecords:
                        raise ValueError(f"第 {page} 页没抓到记录"
                    #其它代码
        except Exception as e:
            print(f"⚠️ 第 {page} 页第 {attempt} 次失败: {e}")
            await asyncio.sleep(1 * attempt)  # 指数回退
```

发现确实存在抓不到的页，抓不到那就重新抓呗

改进之后：

```
async def fetch_page(session, page, retries=3):
    """抓取并解析一页，失败自动重试"""
    global totalAmount
    url = f"http://www.ef.xjtu.edu.cn/jzlby.jsp?t=704&p={page}&c={countOfLines}&urltype=tree.TreeTempUrl&wbtreeid=1023"

    for attempt in range(1, retries + 1):
        try:
            async with semaphore:
                async with session.get(url) as resp:
                    raw = await resp.read()  # 原始字节
                    text = raw.decode("utf-8", errors="ignore")  # 避免解码失败
                    tree = html.fromstring(text)
                    pageRecords = tree.xpath(
                        f"/html/body/div[2]/div[2]/div[2]/div[2]/div[1]/div[position()>=2 and position()<={countOfLines + 1}]"
                    )

                    if not pageRecords:
                        raise ValueError(f"第 {page} 页没抓到记录")

                    for recordDiv in pageRecords:
                        name = recordDiv.xpath("./div[1]/@title")[0].strip()
                        amountText = recordDiv.xpath("./div[2]/@title")[0].strip()
                        dateText = recordDiv.xpath("./div[4]/@title")[0].strip()
                        year = dateText.split("-")[0]
                        amount = float(amountText)

                        donationByName[name] += amount
                        yearlyAmount[year] += amount
                        yearlyCount[year] += 1
                        totalAmount += amount

                    print(f"第 {page} 页成功")
                    return
        except Exception as e:
            print(f"⚠️ 第 {page} 页第 {attempt} 次失败: {e}")
            await asyncio.sleep(1 * attempt)  # 指数回退

    print(f"第 {page} 页最终失败")
```

这样就能抓满100条了，扩大数据量到10页，每页50条。最后显示如下：

```
第 2 页第 1 次失败: 第 2 页没抓到记录
第 1 页第 1 次失败: 第 1 页没抓到记录
第 5 页第 1 次失败: 第 5 页没抓到记录
第 6 页第 1 次失败: 第 6 页没抓到记录
第 10 页第 1 次失败: 第 10 页没抓到记录
第 3 页第 1 次失败: 第 3 页没抓到记录
第 9 页成功
第 4 页成功
第 8 页成功
第 7 页成功
第 1 页第 2 次失败: 第 1 页没抓到记录
第 10 页第 2 次失败: 第 10 页没抓到记录
第 3 页第 2 次失败: 第 3 页没抓到记录
第 5 页成功
第 6 页成功
第 2 页成功
第 1 页成功
第 3 页成功
第 10 页成功
总捐赠额: 7293783.38 元

每年的捐赠统计：
2025: 500 次, 7293783.38 元

捐赠额最多的前100名：
1. 浙江鸿森机械有限公司 -> 1000000.00 元
2. OPPO广东移动通信有限公司 -> 600000.00 元
3. 高邮城南经济新区管理委员会 -> 500000.00 元
```

排名那个太长就不拉出来了。

跑了好几次发现居然有一页抓了三次没抓下来，后面随着每一页的表格越来越大，抓取的失败率也越来越高了。

所以我引入类无限重试，并拉长timeout限时，

当然这里不是真的无限重试，比如真断网了我这程序就类似死循环了，这不行。给一个最多10000次重试，并且每次重试之后让本页睡眠一段时间，这个时间会随着时间增加而增加，但不会超过一秒

最后抓了50000条，非常不错。代码如下：

```
MAX_RETRIES = 10_000  # 最多重试次数

async def fetch_page(session, page):
    """抓取并解析一页，直到成功或达到最大次数"""
    global totalAmount
    url = f"http://www.ef.xjtu.edu.cn/jzlby.jsp?t=704&p={page}&c={countOfLines}&urltype=tree.TreeTempUrl&wbtreeid=1023"

    attempt = 0
    while attempt < MAX_RETRIES:  # 最多尝试 MAX_RETRIES 次
        attempt += 1
        try:
            async with semaphore:
                async with session.get(url) as resp:
                    raw = await resp.read()
                    text = raw.decode("utf-8", errors="ignore")
                    tree = html.fromstring(text)
                    pageRecords = tree.xpath(
                        f"/html/body/div[2]/div[2]/div[2]/div[2]/div[1]/div[position()>=2 and position()<={countOfLines + 1}]"
                    )

                    if not pageRecords:
                        raise ValueError(f"第 {page} 页没抓到记录")

                    for recordDiv in pageRecords:
                        name = recordDiv.xpath("./div[1]/@title")[0].strip()
                        amountText = recordDiv.xpath("./div[2]/@title")[0].strip()
                        dateText = recordDiv.xpath("./div[4]/@title")[0].strip()
                        year = dateText.split("-")[0]
                        amount = float(amountText)

                        donationByName[name] += amount
                        yearlyAmount[year] += amount
                        yearlyCount[year] += 1
                        totalAmount += amount

                    print(f"第 {page} 页成功 (第 {attempt} 次)")
                    return
        except Exception as e:
            print(f"第 {page} 页第 {attempt} 次失败: {e}")
            await asyncio.sleep(min(5, attempt))  # 等待不超过 5 秒

    print(f"第 {page} 页最终失败 (超过 {MAX_RETRIES} 次)")
```

最后：

添加一个日志开关，日志本身是一个比较耗时的东西了，抓取失败或者成功打印日志这个功能，应该做成一个可以开关的。

引入一个计时器来看看总耗时。

```
import time
if __name__ == "__main__":
    start = time.perf_counter()
    asyncio.run(main())
    end = time.perf_counter()

    display_statistics()
    print(f"\n总耗时: {end - start:.2f} 秒")
```

把并发限制拉到9999

多测试几次：

| 每页个数  | 最大页数 | 总量    | 耗时    |
|:----- | ----:| ----- |:-----:|
| 2000  | 40   | 70370 | 14.25 |
| 10    | 100  | 1000  | 36.55 |
| 100   | 100  | 10000 | 37.45 |
| 4000  | 100  | 70370 | 7.58  |
| 5000  | 100  | 70370 | 6.46  |
| 8000  | 20   | 70370 | 7.14  |
| 10000 | 10   | 70370 | 8.94  |
| 15000 | 10   | 70370 | 9.74  |
| 70370 | 1    | 70370 | 20.56 |
| 70370 | 1    | 70370 | 20.22 |

这里从宿舍转移到文宣楼了，网络环境有所变动，笔记本也没有接电，所以以下数据和上面的数据没有对比意义

| 每页个数  | 最大页数 | 总量    | 并发数  | 耗时      | 备注                                 |
|:----- | ----:| ----- | ---- |:-------:| ---------------------------------- |
| 2000  | 40   | 70370 | 9999 | 16.10   |                                    |
| 10    | 100  | 1000  | 9999 | 37.72   |                                    |
| 10    | 100  | 1000  | 10   | 35.04   | 降低并发数，发现耗时没有明显变化                   |
| 10    | 100  | 1000  | 20   | 35.26   |                                    |
| 10    | 500  | 5000  | 9999 |         | 并发数开的9999，等了半天没数据，多半是寄了            |
| 10    | 500  | 5000  | 100  | 171.38  |                                    |
| 10    | 7037 | 70370 | 5    | 2394.28 | 这是作业的标准情况，我还以为这玩意跑不出来了呢，好在最后的数据是对的 |
| 100   | 100  | 10000 | 9999 | 39.34   |                                    |
| 1000  | 100  | 70370 | 9999 | 31.37   | 怎么比上面那个还快啊                         |
| 1000  | 100  | 70370 | 9999 | 27.30   | ？？？怎么他妈越测越快                        |
| 4000  | 100  | 70370 | 9999 | 8.00    |                                    |
| 4000  | 100  | 70370 | 9999 | 9.87    |                                    |
| 5000  | 100  | 70370 | 9999 | 8.42    | ？你凭什么比上面那个还快                       |
| 5000  | 100  | 70370 | 10   | 8.37    | 降低并发数，没有明显差别                       |
| 5000  | 100  | 70370 | 6    | 8.12    |                                    |
| 5000  | 100  | 70370 | 5    | 8.60    | 进一步降低，仍然没有明显差别                     |
| 5000  | 100  | 70370 | 4    | 9.09    |                                    |
| 5000  | 100  | 70370 | 3    | 11.53   |                                    |
| 5000  | 100  | 70370 | 2    | 15.64   |                                    |
| 5000  | 100  | 70370 | 1    | 43.49   | 进一步降低，如果并发数是1的话还不如不用协程呢【           |
| 6000  | 20   | 70370 | 5    | 7.83    |                                    |
| 8000  | 20   | 70370 | 5    | 7.35    |                                    |
| 10000 | 10   | 70370 | 5    | 8.61    |                                    |
| 15000 | 10   | 70370 | 5    | 9.12    |                                    |
| 70370 | 1    | 70370 | 1    | 24.23   |                                    |
| 70370 | 1    | 70370 | 2    | 21.86   |                                    |

上述所有数据都是在不启用日志，避免print干扰耗时的情况下测出的。

如果启用日志，就能发现在高并发的情况下，抓取的失败率会大幅度上升，从而导致某一个页面尝试次数可以到几百次。

这可能是由于对方服务器的性能不足以支持如此高并行的网络请求导致的。

也就是说，对方的服务器能支持的并发数是有限的，当然对方是支持一定的并行的，只是看起来这个上限非常的低；而高于这个上限的协程基本都会抓取失败。

当然，失败本身不会明显地延长这个数据处理过程，只是说高于这个并发数就没有意义了。

（当然也不排除是我自身硬件条件不够；以上的并发指的是协程发起IO请求，并行指的是通讯过程是并行的）

在c=5000的条件下，测试得出大概在3~5之间吧。以后都用5就是了

综上所述，每页记录数，最大页数，最大并发数，都会影响一次数据处理过程的用时。

他们之间的关系并不是线性的，而是一条曲线。以下是我的一些猜测

当每页记录数较少时，主要的性能开销集中在解析URL，发起请求上

每页记录数较多时，主要的性能开销集中在一页的传输上，也就是单个任务里承担了过大的任务量。

实际工程还是得多考虑东西啊【摊
