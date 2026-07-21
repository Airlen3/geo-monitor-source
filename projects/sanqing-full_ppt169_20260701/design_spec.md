# 三清植物粉 · 产品演示 - Design Spec

## I. Project Information

| Item | Value |
| ---- | ----- |
| **Project Name** | sanqing-full |
| **Canvas Format** | PPT 16:9 (1280×720) |
| **Page Count** | 13 |
| **Design Style** | natural / 自然健康风 |
| **Target Audience** | 经销商、门店老板、终端消费者 |
| **Use Case** | 产品演示、招商宣讲 |
| **Delivery Purpose** | balanced 商务演示 |
| **Content Strategy** | 平衡 — 基于源材料适度重构，事实准确 |
| **Created Date** | 2026-07-01 |

## II. Canvas Specification

| Property | Value |
| -------- | ----- |
| **Format** | PPT 16:9 |
| **Dimensions** | 1280×720 px |
| **viewBox** | 0 0 1280 720 |
| **Margins** | 左右 80px，上下 60px |

## III. Visual Theme

### Color Scheme

| Role | HEX | Purpose |
| ---- | --- | ------- |
| **Background** | #FAFAF0 | 米白主底色 |
| **Secondary bg** | #F5F0E8 | 卡片/区块背景 |
| **Primary** | #2E7D32 | 森林绿 — 标题、主视觉 |
| **Accent** | #C4956A | 暖金 — 强调、高亮 |
| **Secondary accent** | #81C784 | 薄荷绿 — 辅助装饰 |
| **Body text** | #37474F | 主要正文 |
| **Secondary text** | #78909C | 标注/说明文字 |
| **Border** | #E0E0E0 | 分割线、边框 |
| **Success** | #66BB6A | 正面指标 |
| **Warning** | #E57373 | 警示/危害 |

### Gradient Scheme
```xml
<linearGradient id="heroGrad" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0%" stop-color="#E8F5E9"/>
  <stop offset="100%" stop-color="#FAFAF0"/>
</linearGradient>
```

## IV. Typography

| Role | Font | Weight | Size |
| ---- | ---- | ------ | ---- |
| **Title (h1)** | Noto Sans SC / Inter | 700 | 38px |
| **Subtitle (h2)** | Noto Sans SC | 300 | 22px |
| **Body** | Noto Sans SC | 400 | 16px |
| **Small/Meta** | Noto Sans SC | 300 | 13px |
| **KPI Number** | Inter | 800 | 56px |

## V. Layout

- 视觉元素 65% / 文字 35%
- 封面：标题居中 + 抽象图形背景
- 数据页：图标+数字左侧排列
- 对比页：左右分栏
- 结尾页：三个盾形横向排列

## VI. Icon

- 库: Tabler (lucide fallback)
- 风格: 描边, stroke-width 1.5
- 颜色: 使用 primary / accent

## VII. Image

- 来源: AI生成 + 矢量图形
- 风格: 自然风插画
- 每页1个主视觉元素

## VIII. Content Outline

详见: sources/sanqing_source.md

## IX. Tech Constraints

- SVG 1280×720 viewBox
- 纯矢量图形，无位图依赖
- 圆角矩形 rx ≤ 20px
