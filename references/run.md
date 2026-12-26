# 独立调用

`scripts/materials.py` 提供两个互不自动触发的本地命令。下例在 PowerShell 7 中运行，`$S` 指向技能目录，`$Conda` 为已验证的 Conda 路径。`$Root` 指向本地图库，`$Deck` 指向用户指定的 PPTX 或 POTX。使用已存在的临时父目录，每次提取选择新的输出目录。

## 只检索

```powershell
$M = Join-Path $S 'scripts/materials.py'
& $Conda run -n base python -B $M search "线粒体" --library $Root --kind 图标 --save .\tmp\candidates.json
& $Conda run -n base python -B $M search "metastasis" --library $Root --kind 模板
```

- 本地检索只读图库根目录的主清单、增量清单、offline.py 生成的 CSV 和书签库。命令不访问网络，不提取媒体。已配置本机图库时可省略 `--library`。需要联网时由 Codex 按[只检索](collection.md#只检索)补查。
- 匹配中英文、编号、素材 ID 和说明，空格表示同时满足。`--kind` 按索引类型精确筛选，省略时跨类型搜索。默认最多显示 20 条，可用 `--limit` 调整。按 `results` 原顺序从 1 编号，展示 `total` 和实际返回数。相同原图路径仅列一次。同名、同 ID 或不同配色的版本分列。
- 默认只打印 JSON。`--save` 另存本地候选清单，文件必须不存在。`original` 为空表示只找到线索。`hd`、`svg`、`ai`、`potx` 有路径表示索引登记了对应文件，实际提取时核验。清单含个人素材路径，留在本机。

PowerShell 7 管道若显示中文乱码，可将命令中的 `run -n base python -B` 改为 `run --no-capture-output -n base python -X utf8 -B`。保存的候选清单使用 UTF-8。

## 只提取

```powershell
$M = Join-Path $S 'scripts/materials.py'
& $Conda run -n base python -B $M extract .\tmp\parts --deck $Deck
& $Conda run -n base python -B $M extract .\tmp\chosen --library $Root --plan .\tmp\candidates.json --pick 1 3
& $Conda run -n base python -B $M extract .\tmp\single --library $Root --id $Id --format hd
```

三条命令独立选择，`$Id` 为用户指定的唯一编号或官方素材 ID。

- `--deck` 直接解析本地 PPTX / POTX 的所有页面。运行时只需 Pillow，无需绑定、检索或打开 PowerPoint。输出 `parse_media/` 和 `parse_items.json`。按[逐页核查](#逐页核查)确认媒体类型和组合，原生图文组合或扁平图片不能认作独立图标。仅外链图片和 Pillow 不支持的格式会中止解析，不报告部分成功为完成。
- `--plan` 与 `--pick` 按上次保存的结果序号读取，校验选中条目与当前库记录一致。`--id` 只接受唯一文件命中，不能用重号猜测。未指定格式时原样复制原图。可指定 `original`、`hd`、`svg`、`ai` 或 `potx`。输出选定文件及 `selection.json`，核对原件和副本 SHA-256。不重搜、不更换版本、不修改源文件，也不创建缺失格式。
- 云端提取由 Codex 按[只提取](collection.md#只提取)操作。本地命令不接收网页链接。

# 第一次绑定

用 PowerShell 7，$S 是当前技能目录，$Conda 为已经核验的 conda.exe。以下用现有 base 环境示例。先按项目要求核实解释器和依赖，不擅自安装。私有配置仅存本机，分享包不含此文件。用户第一次绑定云端时请他指定自己私有的 Gallery 文件夹、本地总库；从当前用户界面核实名字及目录身份，不要猜。拟绑定的目录必须属于用户个人且没有共享标记。

```powershell
& $Conda run -n base python -B "$S\scripts\library.py" setup $folderURL $folderName $displayName $libraryRoot
& $Conda run -n base python -B "$S\scripts\library.py" add .\tmp\bookmarks.csv
& $Conda run -n base python -B "$S\scripts\library.py" find "Breast anterior"
& $Conda run -n base python -B "$S\scripts\library.py" view "catalog-02.html"
```

- setup 独占创建 private.json，记录 folder、folderId、owner、library。仅在用户授权的本地目录建库。首次尚无 catalog.sqlite 时用含表头的 CSV 初始化，已有库先 find。CSV 列为 category,kind,title,address,keywords,notes，UTF-8。add 只新增，完全相同的条目自动跳过。view 使用新文件名。搜索只读，关键词空格表示同时满足。一个模板的组件可各有一条记录，address 指向原作品，notes 写页码、位置和限制。只为有使用权的成图、独立原图或相对路径建条目。--stage 仅用于项目 tmp 内部构建测试。
- 将作品、组件来源和历史检索合入“图标 / 主题 / 图标名”或“模板 / 主题”，演示成图另放“演示”。写入 .url 时只用已核对的官方 HTTPS 地址，InternetShortcut 节内单行 URL；不写入账号信息或令牌。检索开始前先查索引和本地文件。记录查询、官方来源、批次数、选择、放弃理由、用时、清理和验证。不要把未核对结果描述为可用素材。
- 分享时将 SKILL.md、agents/openai.yaml、references 下的说明和空模板、scripts 下的通用代码按白名单打包，保持 biorender-figure/ 顶层。不得直接压缩已绑定目录。只分发干净 ZIP，个人账号和项目配置不进入包。

## PowerPoint 一次导入

用已安装并已登录的 [BioRender 插件](https://help.biorender.com/hc/en-gb/articles/17605429121309-Use-BioRender-in-PowerPoint)。插件登录与网页端独立。不要把多个批次并发交给 Office。优先使用已核验的不抢前台的桌面会话，保持用户窗口与焦点不变。下方脚本会显示临时文稿，用户要求全程后台时仅在独立后台桌面执行。未要求导入时不打开。准备好全部页再操作。

```powershell
& "$S\scripts\import_check.ps1" -Figure $batchTitle -ExpectedSlides $n
```

从已绑定的本人非共享文件夹定位本批唯一作品，在插件内一次选齐所需页面，核对缩略图、范围和数量，再一次提交。控件未显示准确多选数量或无法确认多页范围时，停在当前选择器核对，禁止重启或反复提交。单页和多页流程均需按当前插件版本验收。只在绑定文件夹下读取精确标题，不能用全局搜索命中代替目录确认。

一次只创建一个临时 PPTX，使用 Editable 与 New slide。先确认实际的前置空白页数。核对数量稳定、每个新页有图片、媒体能读取。返回页次和像素，单纯测试默认核验后删除本次临时 br-随机标识.pptx。建库加 -KeepForIndex，后续从返回的 .Path 使用该文件。索引、组件和模板验收通过后，只清理该次自己生成的临时稿。失败先检查日志和本次文稿，禁止自动重试。保留用户文件；不对旧稿运行清理。

### 逐页核查

先按 PPTX 的 `ppt/presentation.xml` 中 `sldIdLst` 与关系表还原插入顺序，跳过已确认的前置空白页，从 1 起编号。比较插入后逐页预览与源页联系表，尤其核对相似模板和首尾页。检查选择窗格、对象独立移动及文本光标，结合原生文本框 `p:sp/p:txBody` 核实文字可编辑性。分别报告独立图片、带文字的组合图、未识别对象及仍待解组的页次。

仅对获准本地保存的素材运行 `batch_parse.py <PPTX> <新输出目录> [--skip N]`。解析器需要 Pillow，只读打开 PPTX，在现有暂存区新建输出目录，目录已存在则报错。按实际前置空白页数设置 `--skip`，默认 0。示例跳过 1 页。解析完成后用[采集清单](collection.md#选择和落图)与解析结果运行只读核查，`batch_audit.py` 向标准输出打印 JSON。

```powershell
& $Conda run -n base python -B "$S\scripts\batch_parse.py" .\tmp\batch.pptx .\tmp\parsed --skip 1
& $Conda run -n base python -B "$S\scripts\batch_audit.py" .\tmp\slides.jsonl .\tmp\parsed\parse_items.json --min-long-side 128
```

- `parse_media/` 按内容哈希保存内嵌位图及可用的 SVG。仅解析含 Pillow 可读内嵌位图的 `p:pic`，不会请求外部链接。SVG 可能包含位图，需另查路径。解析结果与媒体留在本地，禁止随技能打包。
- `parse_items.json` 为数组。每张 PPT 图片记录 `ppt_page`（原 PPT 页码）、`page`（跳过前置页后的页码）及 `no, kind, asset, sha, width, height, effective, text, nested_items, ppt_group_depth`。按图片关联的 BIOJSON 与 SELECTIONIDS 识别类型，`asset` 取原始 source.id，`sha` 为媒体字节的 SHA-256，`effective` 为非透明包围框长边像素，`text` 表示后代有文字，`nested_items` 列出所有后代图片的 `asset, title`。无后代图片时用空数组。
- 单独选入的图标按顶层图片与顶层组合的官方 ID 和出现次数比对。顶层组合记录在 outer_group_ids，保留复合标记，不能把组合内部的子图当成单独命中。order_match 仅核对对象顺序。检查 `missing`、`extra`、`unidentified_nos`，组内图标不计独立命中。存在未识别图片或仍属 PPT 组合的图片时，ids_match 不通过。模板 ID 来自清单，页面吻合度依靠读图确认。检查缺图页、额外页及重复计划页。相同 SHA 只说明媒体字节一致，保留各页引用。按官方 ID 聚合展示非透明有效尺寸较大的版本，原始版本和来源完整保留。带透明孔洞的对象先试相邻路径描摹，与重叠路径结果对照，防止透明区被填实。
- 逐页对照 `group_nos`、`unknown_nos`、`text_picture_nos`、`mixed_nos` 与 `nested`。文字图片仍是图片。脚本未验证文本可编辑性、模板身份、裁剪和图像质量。`raster_px` 依次为图片序号、宽、高、有效长边，`low_px_nos` 提示核查低像素图，不能用整组像素推算子图清晰度。

## Illustrator 与两版校验

使用官方导出完成的作品。PDF 选择矢量文字，导出当前图或多页后核对需要的页码。用 Illustrator COM 的 PDFFileOptions.pageToOpen 定位页面，恢复原设置，保留原始图像、剪切组、矢量对象和文字。在副本中只做比例、翻转、排版、标签、连接线和允许的样式调整。保留同一作品上下文，不将第三方原生组件拆成独立文件分发。由 Illustrator saveAs 保存 .ai，选 pdfCompatible 和 embedLinkedFiles；exportFile 导出配套 SVG，embedRasterImages=true。核对抗体、药物、病灶、大小写和遮挡，不要用手画解剖替代原素材。

```powershell
& "$S\scripts\trace_variant.ps1" -Source .\Fig1.ai -StageDir .\tmp
```

该命令在临时副本中对嵌入图使用 Illustrator 彩色 Image Trace，重开校验后另存 Fig1-vector.ai。只适用于用户有权编辑的完整作品，主稿保留原图。检查透明边缘、细胞层次、剪切和肌肉渐变。与重开主稿及独立浏览器渲染的 SVG 对比。若原始 SVG 已存在并需要 AI，可运行 save_ai.ps1 -Svg .\Fig1.svg -StageDir .\tmp。

仅对自有或明确可独立复用的素材，可用 ppt_assets.py index 源.pptx .\tmp\index 和 bind 源.pptx .\tmp\index.json 布局.svg 结果.svg。bind 中图框含 data-ppt 素材键，仅用于原有素材复用，不生成生物形态。额外来源用 --also 源2.pptx 索引2.json。trace_originals.py 和 vector_icons.py 的分色多边形描摹仅用于平色预览。出现锯齿、白缝或细线断裂时不可直接交稿。

## 清晰度检查与补图

1. 核对原生素材 ID、作品页次、视角、着色、透明度和结构。优先使用 PPT 内同版本的原生矢量，检查 SVG 是否含实际路径及外链。其次查本地同款高清原图。比较去除透明边距后的有效像素。同名、同源但样式不同的版本单列，保留原始文件。
2. 对需要描摹的位图，先抽取细线、纯白、半透明、小图和多色样本试描。在 Illustrator 30 的 Image Trace 中先试彩色重叠填充，展开为可编辑的贝塞尔路径。保护真白结构，避免直接忽略全部白色。全图透明度一致时记录并还原组透明度。局部渐变和半透明区域逐项对照。用放大图检查边缘、内部孔洞、细突起与轮廓，选定设置后再批量做。上面的 trace_variant.ps1 仅用于整稿副本试描，未实现这些逐项保护。
3. 将每个 SVG 按源图画布、方向和像素尺寸渲染成透明 PNG，禁止单独裁边、铺底或重新对齐。用已有 Pillow、NumPy 和 OpenCV 环境比较，批处理可逐对调用同一函数 `measure(src, dst, min_long_side=128)`。

```powershell
& $Conda run -n base python -B "$S\scripts\check_fidelity.py" .\tmp\原图.png .\tmp\渲染.png --min-long-side 128
```

脚本输出 JSON。源图透明度峰值的 45% 用于确定有效像素和边缘。下列任一情况标记 `review=true`，`reasons` 记录原因。

- 有效长边小于 128 px，可按成图中图标的实际印刷长边（英寸）乘目标 ppi 调整。
- 透明度加权的轮廓交并比低于 0.95，或允许 1 px 偏移后仍有超过 2% 的双向轮廓误差。
- 源图内部出现疑似漏底像素，或在纯黑与纯白背景合成后的平均绝对色差超过 10 个灰阶单位。

这些阈值用于初筛。脚本无法确认图标身份，也可能漏掉内部锯齿、白色填充缝或原图本身的模糊。集中查看疑点与抽样对照图。原图清晰但描摹变差时，先调整描摹或保留高清原图。源图确有缺陷时按下列步骤补图。

4. 按原生 ID 和版本合并待补项，只在已核验的私有文件夹新建本批 Illustration。用 BioRender 网页编辑器复制或重新选取对应的原生图标。模板只解组副本，保留组合内部结构。扩画布后在 Transform 锁定宽高比，逐个放大对象本身，复杂对象单页放置。确认尺寸变化、边界、无重叠和保存状态。浏览器缩放、画布视图缩放、截图与 PNG 插值均不能证明增加了细节。
5. 按上文 PowerPoint 一次导入流程，用 Editable 和 New slide，建库时加 -KeepForIndex。核查新媒体与源 ID 的对应关系、有效像素增幅、透明度和细节，重新描摹后再比一轮。只有确认同款且质量提升才登记为高清备选。索引记录新旧路径、来源作品与页码、有效尺寸、质检结果及待补原因。未通过时保留旧件并标记待补。
6. 优先用后台浏览器和不抢焦点的脚本。要求全程后台时，若登录、插件窗口或 Illustrator 必须前台交互，先保留待办并继续离线核查。不要唤起前台窗口、切换用户文档或把待补项计为已导入。

## 离线建库

1. 先查现有的分类目录、匹配清单及 SQLite。原始来源独立于当前会话的账号绑定。只有获准为个人用途单独留存的图片才可作为独立文件入库。遇到只允许整图使用的条目，保留作品链接和页内位置。
2. 使用 ppt_assets.py index 得到逐页对象索引和缩略图。对照具体图片与图注构建 UTF-8 清单，按 PPT 实际页码和媒体路径选图。不要把重复出现的同一媒体错当成一份独立对象。对解组后多层组成的细胞，核对它的轮廓、细胞核和颗粒属于同一图标。
3. collect_icons.py 的 CSV 表头为 category,title,media,page。media 如 ppt/media/image1.png，多个以 | 连接。单图保留原字节。多图选择该页这些文件的全部引用，按 XML 顺序重放未变换的矩形图片。遇到裁剪、翻转、分组或效果先用 PowerPoint 核实，不能按普通位图强行合并。
4. export_templates.ps1 的 CSV 表头为 page,category,title。使用 Windows 桌面 PowerPoint，在无窗口副本中按页插入和递归解组。输出 PNG、POTX。原始图片、文字、层次、比例、主题及套用母版的效果需逐批看图确认。图层解组无法拆开本身已合成的单张位图。
5. 在图标目录内或模板旁放同名 .url，指向原条目。只有上级来源时写成“来源 · 作品名.url”。按清晰度检查与补图流程验收矢量备选，再用 offline.py 建立缩略图库与 CSV。--components 仅对已授权的 POTX 保存内嵌 PNG/JPEG 文件。图标识别必须由人或模型核对，不凭颜色或形状指定免疫亚型。
6. 验收时比对原件哈希和页数，检查 PNG 透明边缘、SVG 是否含真实路径、模板是否可重新打开、组件数是否合理。备选 SVG 不替代原图。在各主题下分别归档模板和独立图标，关联原图、原生或嵌图 SVG、Illustrator 描摹备选及其质检状态。按批次追加增量索引，后续检索同时查主库和各增量，禁止把已入库的材料或个人配置打入分享包。

## Responder 复现

以 4∶3 画板为基准。先检查图库中是否已有“演示/复现/素材映射.csv”。如没有，按 role,file 两列准备 UTF-8 CSV，路径以 CSV 所在目录为基准，使用透明 PNG。DRG 为脊髓横断面与右侧背根神经节，Breast_anterior 为乳腺正面，Patient 为女性正面上身，Breast_tumor 为病灶，DC、T_cell、NK_cell 为三种免疫细胞，Rimegepant_symbol 为胶囊，Antibody 为抗体。不得用普通细胞的颜色确定亚型。

运行 responder.py 映射.csv 新稿.svg。原稿有独立的 Anti-PD-1_ 矢量路径时可追加 --antibody-source 原稿.svg 代替 Antibody。保留七处英文标签，确认左上背根神经节的连线止于病灶附近、红叉没有压到药名、右侧患者的标记与原图同侧。遇到素材比例不同先校对位置。再用 save_ai.ps1 导出同名 AI 并重开检查。将原图、复现稿和本地映射分开保存。
