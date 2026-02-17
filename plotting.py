from typing import Optional

import matplotlib.pyplot as plt
import pandas as pd


def plot_price_with_ma(
    df: pd.DataFrame,
    title: Optional[str] = None,
    show: bool = True,
    save_path: Optional[str] = None,
) -> None:
    """
    绘制收盘价及多条移动平均线。
    """
    if df.empty:
        raise ValueError("数据为空，无法绘图。")

    plt.figure(figsize=(10, 5))
    df["close"].plot(label="Close", color="black", linewidth=1.2)

    for window, color in [(5, "blue"), (10, "orange"), (20, "green"), (30, "red")]:
        col = f"ma{window}"
        if col in df.columns:
            df[col].plot(label=f"MA{window}", linewidth=1)

    plt.legend()
    plt.xlabel("Date")
    plt.ylabel("Price")
    if title:
        plt.title(title)
    plt.grid(True, linestyle="--", alpha=0.3)

    if save_path:
        plt.tight_layout()
        plt.savefig(save_path, dpi=150)

    if show:
        plt.tight_layout()
        plt.show()

