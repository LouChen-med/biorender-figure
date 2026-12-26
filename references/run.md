# 第一次绑定

用 PowerShell 7，$S 是当前技能目录，$Conda 为已经核验的 conda.exe。以下用现有 base 环境示例。先按项目要求核实解释器和依赖，不擅自安装。私有配置仅存本机，分享包不含此文件。用户第一次使用时请他指定自己私有的 Gallery 文件夹、本地总库；从当前用户界面核实名字及目录身份，不要猜。拟绑定的目录必须属于用户个人且没有共享标记。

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

用已安装并已登录的 [BioRender 插件](https://help.biorender.com/hc/en-gb/articles/17605429121309-Use-BioRender-in-PowerPoint)。插件登录与网页端独立。不要把多个批次并发交给 Office。桌面 PowerPoint 插件需交互式会话，会显示临时演示文稿。未要求导入时不打开。准备好全部页再操作。

```powershell
& "$S\scripts\import_check.ps1" -Figure $batchTitle -ExpectedSlides $n
```

优先一份多页作品。若多个单页作品在同一选择器内均可见，改用 -Figure @($title1,$title2) -ExpectedSlides 2。控件未显示准确多选数量或无法确认多页范围时，停在当前选择器核对，禁止重启或反复提交。真实单页流程已验证，多页和多选随插件版本变化，需要现场验收。只在绑定文件夹下读取精确标题，不能用全局搜索命中代替目录确认。

一次只创建一个临时 PPTX，使用 Editable 与 New slide。第 1 页空白。核对数量稳定、每个新页有图片、媒体能读取。返回页次和像素，单纯测试默认核验后删除本次临时 br-随机标识.pptx。建库加 -KeepForIndex，后续从返回的 .Path 使用该文件。索引、组件和模板验收通过后，只清理该次自己生成的临时稿。失败先检查日志和本次文稿，禁止自动重试。保留用户文件；不对旧稿运行清理。

## Illustrator 与两版校验

使用官方导出完成的作品。PDF 选择矢量文字，导出当前图或多页后核对需要的页码。用 Illustrator COM 的 PDFFileOptions.pageToOpen 定位页面，恢复原设置，保留原始图像、剪切组、矢量对象和文字。在副本中只做比例、翻转、排版、标签、连接线和允许的样式调整。保留同一作品上下文，不将第三方原生组件拆成独立文件分发。由 Illustrator saveAs 保存 .ai，选 pdfCompatible 和 embedLinkedFiles；exportFile 导出配套 SVG，embedRasterImages=true。核对抗体、药物、病灶、大小写和遮挡，不要用手画解剖替代原素材。

```powershell
& "$S\scripts\trace_variant.ps1" -Source .\Fig1.ai -StageDir .\tmp
```

该命令在临时副本中对嵌入图使用 Illustrator 彩色 Image Trace，重开校验后另存 Fig1-vector.ai。只适用于用户有权编辑的完整作品，主稿保留原图。检查透明边缘、细胞层次、剪切和肌肉渐变。与重开主稿及独立浏览器渲染的 SVG 对比。若原始 SVG 已存在并需要 AI，可运行 save_ai.ps1 -Svg .\Fig1.svg -StageDir .\tmp。

仅对自有或明确可独立复用的素材，可用 ppt_assets.py index 源.pptx .\tmp\index 和 bind 源.pptx .\tmp\index.json 布局.svg 结果.svg。bind 中图框含 data-ppt 素材键，仅用于原有素材复用，不生成生物形态。额外来源用 --also 源2.pptx 索引2.json。对有独立使用权的平色 PNG，可选 trace_originals.py 输入目录 输出目录 --jobs 8，需 Pillow、OpenCV、NumPy，按内容哈希和色数缓存。限平色输入，有半透明或复杂渐变时优先原图。

## 离线建库

1. 先查现有的分类目录、匹配清单及 SQLite。原始来源独立于当前会话的账号绑定。只有获准为个人用途单独留存的图片才可作为独立文件入库。遇到只允许整图使用的条目，保留作品链接和页内位置。
2. 使用 ppt_assets.py index 得到逐页对象索引和缩略图。对照具体图片与图注构建 UTF-8 清单，按 PPT 实际页码和媒体路径选图。不要把重复出现的同一媒体错当成一份独立对象。对解组后多层组成的细胞，核对它的轮廓、细胞核和颗粒属于同一图标。
3. collect_icons.py 的 CSV 表头为 category,title,media,page。media 如 ppt/media/image1.png，多个以 | 连接。单图保留原字节。多图选择该页这些文件的全部引用，按 XML 顺序重放未变换的矩形图片。遇到裁剪、翻转、分组或效果先用 PowerPoint 核实，不能按普通位图强行合并。
4. export_templates.ps1 的 CSV 表头为 page,category,title。使用 Windows 桌面 PowerPoint，在无窗口副本中按页插入和递归解组。输出 PNG、POTX。原始图片、文字、层次、比例、主题及套用母版的效果需逐批看图确认。图层解组无法拆开本身已合成的单张位图。
5. 在图标目录内或模板旁放同名 .url，指向原条目。只有上级来源时写成“来源 · 作品名.url”。使用 vector_icons.py 保存可选 SVG 描摹副本，再用 offline.py 建立缩略图库与 CSV。--components 仅对已授权的 POTX 保存内嵌 PNG/JPEG 文件。图标识别必须由人或模型核对，不凭颜色或形状指定免疫亚型。
6. 验收时比对原件哈希和页数，检查 PNG 透明边缘、SVG 是否含真实路径、模板是否可重新打开、组件数是否合理。备选 SVG 不替代原图。按新批次命名索引，禁止把已入库的材料或个人配置打入分享包。

## Responder 复现

以 4∶3 画板为基准。先检查图库中是否已有“演示/复现/素材映射.csv”。如没有，按 role,file 两列准备 UTF-8 CSV，路径以 CSV 所在目录为基准，使用透明 PNG。DRG 为脊髓横断面与右侧背根神经节，Breast_anterior 为乳腺正面，Patient 为女性正面上身，Breast_tumor 为病灶，DC、T_cell、NK_cell 为三种免疫细胞，Rimegepant_symbol 为胶囊，Antibody 为抗体。不得用普通细胞的颜色确定亚型。

运行 responder.py 映射.csv 新稿.svg。原稿有独立的 Anti-PD-1_ 矢量路径时可追加 --antibody-source 原稿.svg 代替 Antibody。保留七处英文标签，确认左上背根神经节的连线止于病灶附近、红叉没有压到药名、右侧患者的标记与原图同侧。遇到素材比例不同先校对位置。再用 save_ai.ps1 导出同名 AI 并重开检查。将原图、复现稿和本地映射分开保存。
