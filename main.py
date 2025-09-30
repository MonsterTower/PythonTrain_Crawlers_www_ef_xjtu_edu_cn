import math
import asyncio
from collections import defaultdict

import time
import aiohttp
from lxml import html

countOfLines = 10
totalRecords = 70370
maxPagesTest = 7037
countOfPages = math.ceil(totalRecords / countOfLines)
openLog = False

donationByName = defaultdict(float)  # 每个个人/单位的捐赠总额
yearlyAmount = defaultdict(float)    # 每年的捐赠总额
yearlyCount = defaultdict(int)       # 每年的捐赠次数
totalAmount = 0.0                    # 全部捐赠额

semaphore = asyncio.Semaphore(5)  # 限制并发量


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

                    if openLog:
                        print(f"第 {page} 页成功 (第 {attempt} 次)")
                    return
        except Exception as e:
            if openLog:
                print(f"第 {page} 页第 {attempt} 次失败: {e}")
            await asyncio.sleep(min(1, attempt*0.1))  # 等待不超过 5 秒
    if openLog:
        print(f"第 {page} 页最终失败 (超过 {MAX_RETRIES} 次)")


async def main():
    timeout = aiohttp.ClientTimeout(total=1000000)
    async with aiohttp.ClientSession(timeout = timeout) as session:
        tasks = [fetch_page(session, page) for page in range(1, min(countOfPages, maxPagesTest) + 1)]
        await asyncio.gather(*tasks)


def display_statistics():
    print(f"总捐赠额: {totalAmount:.2f} 元")
    display_yearly_datas()
    display_top100()


def display_yearly_datas():
    print(f"总捐赠次数: {sum(yearlyCount.values())} 次")
    print("\n每年的捐赠统计：")
    for year in sorted(yearlyAmount.keys()):
        print(f"{year}: {yearlyCount[year]} 次, {yearlyAmount[year]:.2f} 元")


def display_top100():
    print("\n捐赠额最多的前100名：")
    top100 = sorted(donationByName.items(), key=lambda x: x[1], reverse=True)[:100]
    for rank, (name, amount) in enumerate(top100, start=1):
        print(f"{rank}. {name} -> {amount:.2f} 元")



if __name__ == "__main__":
    start = time.perf_counter()
    asyncio.run(main())
    end = time.perf_counter()

    display_statistics()
    print(f"\n总耗时: {end - start:.2f} 秒")

