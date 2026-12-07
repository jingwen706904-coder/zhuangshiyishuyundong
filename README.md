# 装饰艺术运动文献解析

本仓库收录「装饰艺术运动」相关文献的高精度 API 解析结果，以及基于解析稿完成的结构与内容分析。

## 批次目录

| 批次 | 内容 | 解析方式 |
| --- | --- | --- |
| [`2026-12-07_ArtDeco_20papers/`](2026-12-07_ArtDeco_20papers/README.md) | 20 篇开放获取论文（设计史研究偏向），255 页，VLM 高精度 + OCR；含第一轮结构分析与[第二轮 79 页深度精读](2026-12-07_ArtDeco_20papers/deep_read/README.md) | TextIn xParse API `parse_mode=vlm` |
| 根目录（本 README 以下） | Owen Jones《装饰的文法》(1856)，612 页 | MinerU API v4 `model_version=vlm` + OCR |

---

## 批次一：Owen Jones《装饰的文法》(1856)

本仓库根目录收录 **桌面「装饰艺术运动」文件夹** 中 Owen Jones *The Grammar of Ornament*（London: Day & Son, 1856）的高精度 API 解析结果，以及基于解析稿完成的结构与内容分析。

## 本次工作

| 环节 | 说明 |
| --- | --- |
| 源文件 | `装饰艺术运动_文献PDF/01_OwenJones_The_Grammar_of_Ornament_1856.pdf`（Internet Archive 扫描本，612 页） |
| 解析 | MinerU 精准解析 API v4，**强制 VLM 高精度模型**（`model_version=vlm`）并**启动 OCR**（`is_ocr=true`），`language=en` |
| 分片 | 612 页超过单文件 200 页上限，切为 4 片 × 153 页分别解析后合并；4/4 成功 |
| 输出 | 完整 Markdown 全文（约 474 KB，746 处图版图像引用）、4 个分片原始 Markdown 与解析元数据 |
| 分析 | 全书结构分析、37 条命题重点总结、知识点速查 |

## 仓库文件

```
README.md                                  本说明
01_结构与内容分析报告.md                    全书结构、重点、与装饰艺术运动课题的关联
02_重点与知识点速查.md                      37 条命题速查、术语、配色规则、评析清单
parsed/
  OwenJones_Grammar_of_Ornament_1856_全文.md   4 片合并后的完整解析稿
  part01_0001-0153.md … part04_0460-0612.md    各分片原始 full.md
  _parse_run.json                          API 参数、批次号、完成时间
  _parse_manifest.json                     各分片状态与页码范围
tools/
  mineru_vlm_parse.py                     可复现的 VLM+OCR 批量解析脚本
```

> **图片说明**：解析产生的 746 张图版图片（约 88 MB）保存在本地 `01_OwenJones_The_Grammar_of_Ornament_1856/API_VLM_OCR/part*/images/`，因体积与扫描本版权考量未上传；合并全文中的图片引用指向这些本地目录。原始 PDF 亦未上传。
> 本地另保留 4 份此前由 MinerU 客户端生成的分段 Markdown（`MinerU_markdown_*.md`），属片段且与本次 API 结果重复，未推送。

## 解析参数留痕

```json
{
  "api": "https://mineru.net/api/v4/file-urls/batch",
  "model_version": "vlm",
  "is_ocr": true,
  "language": "en",
  "enable_formula": true,
  "enable_table": true,
  "batch_id": "c62280be-b42b-43f8-a4eb-a5b9e73c5967",
  "files": 4,
  "source_pages": 612
}
```

## 原书结构一览

1. **卷首理论**：对开本版序言、序言 → **37 条 GENERAL PRINCIPLES（命题）** → LIST OF PLATES 图版目录
2. **正文 20 章**：原始部落、埃及、亚述与波斯、希腊、庞贝、罗马、拜占庭、阿拉伯、土耳其、摩尔（阿尔罕布拉）、波斯、印度、印度教、中国、凯尔特、中世纪、文艺复兴、伊丽莎白、意大利、自然中的叶与花（图版 1–100 及增补版）
3. **收束**：第 XX 章以植物生长规律回证"形式多变、原则不变"，与卷首几何／程式化命题形成闭环

## 引用提示

扫描本含德文、法文图版标签与馆藏编号，VLM+OCR 对 19 世纪彩色石版图的文字识别存在少量噪声（如 `TAFEL XXXI`、`$\{\times\}$`、`SPECIAL 92-B`）。正式引用前建议对照原扫描页核字。原书为公有领域，扫描本来源：Internet Archive / Getty Research Institute（`gri_33125008700086`）。
