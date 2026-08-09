"""检查中证指数接口是否能返回目标指数的准确 PE 数据。"""

from datetime import date, timedelta

import akshare as ak

INDICES = {
    "上证指数": "000001",
    "深证成指": "399001",
    "创业板指": "399006",
    "科创50": "000688",
}


def main() -> None:
    end_date = date.today()
    start_date = end_date - timedelta(days=14)

    for expected_name, code in INDICES.items():
        try:
            data = ak.stock_zh_index_hist_csindex(
                symbol=code,
                start_date=start_date.strftime("%Y%m%d"),
                end_date=end_date.strftime("%Y%m%d"),
            )
            if data.empty:
                print(f"{expected_name} ({code}) | 无数据")
                continue

            latest = data.iloc[-1]
            actual_name = latest.get("指数中文简称", "")
            data_date = latest.get("日期", "")
            rolling_pe = latest.get("滚动市盈率", "")
            print(
                f"{expected_name} ({code}) | 接口名称={actual_name} | "
                f"日期={data_date} | PE(TTM)={rolling_pe}"
            )
        except Exception as exc:
            print(f"{expected_name} ({code}) | {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()
