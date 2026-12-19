import os
import sys
import tempfile
import json

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from PyQt5.QtCore import QCoreApplication

from services.import_export import ImportExportService


class _Signal:
    def emit(self, *args, **kwargs):
        return None


class _DataManager:
    def __init__(self):
        self.data = {}
        self.data_changed = _Signal()


def _run_import(html: str):
    with tempfile.TemporaryDirectory() as td:
        fp = os.path.join(td, "bookmarks.html")
        with open(fp, "w", encoding="utf-8") as f:
            f.write(html)
        dm = _DataManager()
        svc = ImportExportService(dm)
        return svc.import_html(fp), dm.data


def _run_import_path(file_path: str):
    dm = _DataManager()
    svc = ImportExportService(dm)
    return svc.import_html(file_path), dm.data


def _collect_urls(data: dict):
    urls = []

    def walk(node: dict):
        if not isinstance(node, dict):
            return
        for item in node.values():
            if not isinstance(item, dict):
                continue
            if item.get("type") == "url":
                urls.append(item.get("url", ""))
            elif item.get("type") == "folder":
                walk(item.get("children", {}))

    walk(data)
    return urls


def _max_folder_depth(data: dict):
    def walk(node: dict, depth: int):
        if not isinstance(node, dict):
            return depth
        max_depth = depth
        for item in node.values():
            if not isinstance(item, dict):
                continue
            if item.get("type") == "folder":
                max_depth = max(max_depth, walk(item.get("children", {}), depth + 1))
        return max_depth

    return walk(data, 0)

def _collect_item_names(data: dict):
    names = []

    def walk(node: dict):
        if not isinstance(node, dict):
            return
        for key, item in node.items():
            if isinstance(key, str):
                names.append(key)
            if not isinstance(item, dict):
                continue
            if item.get("type") == "folder":
                walk(item.get("children", {}))

    walk(data)
    return names


def main():
    _ = QCoreApplication.instance() or QCoreApplication([])

    html = """<!DOCTYPE NETSCAPE-Bookmark-file-1>
<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
  <DT><H3 ADD_DATE="1610000000">Folder</H3>
  <DL><p>
    <DT><A HREF="https://example.com">Example</A>
    <DT><A HREF="javascript:alert('x')">Bad</A>
    <DT><A HREF="data:text/html;base64,PGgxPkJBRDwvaDE+">Bad2</A>
  </DL><p>
</DL><p>
"""

    count, data = _run_import(html)
    if count != 2:
        print(data)
        raise SystemExit(f"import_html regression failed: expected 2, got {count}")

    html_no_dl = """<!DOCTYPE NETSCAPE-Bookmark-file-1>
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DT><H3>Folder</H3>
<DT><A HREF="https://example.com">Example</A>
<DT><A HREF="javascript:alert(1)">Bad</A>
"""
    count, data = _run_import(html_no_dl)
    if count != 1:
        print(data)
        raise SystemExit(f"import_html(no_dl) regression failed: expected 1, got {count}")
    imported_root_keys = [k for k in data.keys() if k.startswith("已导入(HTML)")]
    if len(imported_root_keys) != 1:
        print(data)
        raise SystemExit(f"import_html(no_dl) regression failed: expected root folder '已导入(HTML)', got {list(data.keys())}")

    html_dup = """<!DOCTYPE NETSCAPE-Bookmark-file-1>
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
  <DT><H3>Folder</H3>
  <DL><p>
    <DT><A HREF="https://example.com/1">Same</A>
    <DT><A HREF="https://example.com/2">Same</A>
  </DL><p>
  <DT><H3>Folder</H3>
  <DL><p>
    <DT><A HREF="https://example.com/3">Only</A>
  </DL><p>
</DL><p>
"""
    count, data = _run_import(html_dup)
    if count != 5:
        print(data)
        raise SystemExit(f"import_html(dup_names) regression failed: expected 5, got {count}")
    imported_root_keys = [k for k in data.keys() if k.startswith("已导入(HTML)")]
    if len(imported_root_keys) != 1:
        print(data)
        raise SystemExit(f"import_html(dup_names) regression failed: expected root folder '已导入(HTML)', got {list(data.keys())}")
    root = data[imported_root_keys[0]]["children"]
    if "Folder" not in root or "Folder (1)" not in root:
        print(root.keys())
        raise SystemExit("import_html(dup_names) regression failed: expected duplicated folders to be renamed")
    folder_children = root["Folder"]["children"]
    if "Same" not in folder_children or "Same (1)" not in folder_children:
        print(folder_children.keys())
        raise SystemExit("import_html(dup_names) regression failed: expected duplicated urls to be renamed")

    html_special = """<!DOCTYPE NETSCAPE-Bookmark-file-1>
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
  <DT><H3></H3>
  <DL><p>
    <DT><A HREF="https://example.com/empty"></A>
    <DT><A HREF="https://example.com/special">A&amp;B &lt;C&gt; &quot;D&quot; &#039;E&#039;</A>
  </DL><p>
</DL><p>
"""
    count, data = _run_import(html_special)
    if count != 3:
        print(data)
        raise SystemExit(f"import_html(special_chars) regression failed: expected 3, got {count}")  # 2026-04-01 00:00 回归加固：空标题/特殊字符不应导致导入异常
    imported_root_keys = [k for k in data.keys() if k.startswith("已导入(HTML)")]
    if len(imported_root_keys) != 1:
        print(data)
        raise SystemExit(f"import_html(special_chars) regression failed: expected root folder '已导入(HTML)', got {list(data.keys())}")
    root = data[imported_root_keys[0]]["children"]
    if "未命名文件夹" not in root:
        print(root.keys())
        raise SystemExit("import_html(special_chars) regression failed: expected unnamed folder fallback")  # 2026-04-01 00:00 回归加固：空H3应回退为未命名文件夹

    html_parallel_folders = """<!DOCTYPE NETSCAPE-Bookmark-file-1>
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
  <DT><H3>F1</H3>
  <DL><p>
    <DT><A HREF="https://example.com/1">L1</A>
  </DL><p>
  <DT><H3>F2</H3>
  <DL><p>
    <DT><A HREF="https://example.com/2">L2</A>
  </DL><p>
</DL><p>
"""
    count, data = _run_import(html_parallel_folders)
    if count != 4:
        print(data)
        raise SystemExit(f"import_html(parallel_folders) regression failed: expected 4, got {count}")  # 2026-04-01 00:00 回归加固：平行目录不应被误解析为层层嵌套
    imported_root_keys = [k for k in data.keys() if k.startswith("已导入(HTML)")]
    if len(imported_root_keys) != 1:
        print(data)
        raise SystemExit(f"import_html(parallel_folders) regression failed: expected root folder '已导入(HTML)', got {list(data.keys())}")
    root = data[imported_root_keys[0]]["children"]
    if "F1" not in root or "F2" not in root:
        print(root.keys())
        raise SystemExit("import_html(parallel_folders) regression failed: expected F1 and F2 at same level")  # 2026-04-01 00:00 回归加固：F1/F2 必须为同级目录
    if "F2" in root["F1"].get("children", {}):
        raise SystemExit("import_html(parallel_folders) regression failed: F2 was incorrectly nested under F1")  # 2026-04-01 00:00 回归加固：避免阶梯式嵌套回归
    max_depth = _max_folder_depth(data)
    if max_depth > 5:
        raise SystemExit(f"import_html(parallel_folders) regression failed: unexpected depth {max_depth}")  # 2026-04-01 00:00 回归加固：层级不应异常增深

    html_multiline_tags = """<!DOCTYPE NETSCAPE-Bookmark-file-1>
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
  <DT><H3>MultiLine</H3>
  <DL><p>
    <DT><A
HREF="https://example.com/m1"
>M1</A>
    <DT><A
HREF="https://example.com/m2"
>M2</A>
  </DL><p>
  <DT><H3>NextFolder</H3>
  <DL><p>
    <DT><A
HREF="https://example.com/n1"
>N1</A>
  </DL><p>
</DL><p>
"""
    count, data = _run_import(html_multiline_tags)
    if count != 5:
        print(data)
        raise SystemExit(f"import_html(multiline) regression failed: expected 5, got {count}")  # 2026-04-01 00:00 回归加固：标签跨行不应导致丢失或错层
    imported_root_keys = [k for k in data.keys() if k.startswith("已导入(HTML)")]
    if len(imported_root_keys) != 1:
        print(data)
        raise SystemExit(f"import_html(multiline) regression failed: expected root folder '已导入(HTML)', got {list(data.keys())}")
    root = data[imported_root_keys[0]]["children"]
    if "MultiLine" not in root or "NextFolder" not in root:
        print(root.keys())
        raise SystemExit("import_html(multiline) regression failed: expected MultiLine and NextFolder at same level")
    if "NextFolder" in root["MultiLine"].get("children", {}):
        raise SystemExit("import_html(multiline) regression failed: NextFolder was incorrectly nested under MultiLine")  # 2026-04-01 00:00 回归加固：避免跨行标签导致的阶梯式嵌套回归

    html_mixed_case = """<!DOCTYPE NETSCAPE-Bookmark-file-1>
<TiTlE>Bookmarks</TiTlE>
<h1>Bookmarks</h1>
<dL><p>
  <dT><h3>CaseFolder</h3>
  <Dl><p>
    <dT><a HrEf="https://example.com/case1">C1</a>
  </dL><p>
  <DT><H3>CaseFolder2</H3>
  <DL><P>
    <DT><A HREF="https://example.com/case2">C2</A>
  </DL><P>
</DL><p>
"""
    count, data = _run_import(html_mixed_case)
    if count != 4:
        print(data)
        raise SystemExit(f"import_html(mixed_case) regression failed: expected 4, got {count}")  # 2026-04-01 00:00 回归加固：大小写混用不应导致解析失败或错层
    imported_root_keys = [k for k in data.keys() if k.startswith("已导入(HTML)")]
    if len(imported_root_keys) != 1:
        print(data)
        raise SystemExit(f"import_html(mixed_case) regression failed: expected root folder '已导入(HTML)', got {list(data.keys())}")
    root = data[imported_root_keys[0]]["children"]
    if "CaseFolder" not in root or "CaseFolder2" not in root:
        print(root.keys())
        raise SystemExit("import_html(mixed_case) regression failed: expected CaseFolder and CaseFolder2 at same level")

    html_partial_closing = """<!DOCTYPE NETSCAPE-Bookmark-file-1>
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
  <DT><H3>Outer</H3>
  <DL><p>
    <DT><H3>Inner</H3>
    <DL><p>
      <DT><A HREF="https://example.com/in1">IN1</A>
    <DT><A HREF="https://example.com/in2">IN2</A>
  </DL><p>
  <DT><H3>After</H3>
  <DL><p>
    <DT><A HREF="https://example.com/a1">A1</A>
  </DL><p>
</DL><p>
"""
    count, data = _run_import(html_partial_closing)
    if count != 6:
        print(data)
        raise SystemExit(f"import_html(partial_closing) regression failed: expected 6, got {count}")  # 2026-04-01 00:00 回归加固：缺少部分闭合标签不应导致后续目录错层
    imported_root_keys = [k for k in data.keys() if k.startswith("已导入(HTML)")]
    if len(imported_root_keys) != 1:
        print(data)
        raise SystemExit(f"import_html(partial_closing) regression failed: expected root folder '已导入(HTML)', got {list(data.keys())}")
    root = data[imported_root_keys[0]]["children"]
    if "Outer" not in root:
        print(root.keys())
        raise SystemExit("import_html(partial_closing) regression failed: expected Outer at root")
    outer_children = root["Outer"]["children"]
    if "Inner" not in outer_children or "After" not in outer_children:
        print(outer_children.keys())
        raise SystemExit("import_html(partial_closing) regression failed: expected Inner and After under Outer")
    if "After" in outer_children["Inner"].get("children", {}):
        raise SystemExit("import_html(partial_closing) regression failed: After was incorrectly nested under Inner")  # 2026-04-01 00:00 回归加固：避免缺失闭合导致阶梯式嵌套回归

    html_url_edge = """<!DOCTYPE NETSCAPE-Bookmark-file-1>
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
  <DT><H3>Edge</H3>
  <DL><p>
    <DT><A HREF="">EmptyHref</A>
    <DT><A HREF="   ">SpacesHref</A>
    <DT><A HREF="https://example.com/ok">OK</A>
    <DT><A HREF="/relative/path">Rel</A>
    <DT><A HREF="javascript:alert(1)">Bad</A>
  </DL><p>
</DL><p>
"""
    count, data = _run_import(html_url_edge)
    if count != 3:
        print(data)
        raise SystemExit(f"import_html(url_edge) regression failed: expected 3, got {count}")
    imported_root_keys = [k for k in data.keys() if k.startswith("已导入(HTML)")]
    if len(imported_root_keys) != 1:
        print(data)
        raise SystemExit(f"import_html(url_edge) regression failed: expected root folder '已导入(HTML)', got {list(data.keys())}")
    urls = [u for u in _collect_urls(data) if isinstance(u, str) and u.strip()]
    if "https://example.com/ok" not in urls or "/relative/path" not in urls:
        raise SystemExit(f"import_html(url_edge) regression failed: expected urls missing, got {urls}")
    if any(u.strip().lower().startswith(("javascript:", "data:", "vbscript:", "#")) for u in urls):
        raise SystemExit(f"import_html(url_edge) regression failed: unsafe urls were imported: {urls}")

    long_url = "https://example.com/" + ("a" * 5000)
    html_long_url = f"""<!DOCTYPE NETSCAPE-Bookmark-file-1>
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
  <DT><H3>Long</H3>
  <DL><p>
    <DT><A HREF="{long_url}">LongUrl</A>
  </DL><p>
</DL><p>
"""
    count, data = _run_import(html_long_url)
    if count != 2:
        print(data)
        raise SystemExit(f"import_html(long_url) regression failed: expected 2, got {count}")
    urls = [u for u in _collect_urls(data) if isinstance(u, str) and u.strip()]
    if long_url not in urls:
        raise SystemExit("import_html(long_url) regression failed: long url was not imported")

    with tempfile.TemporaryDirectory() as td:
        bulk_path = os.path.join(td, "bulk.html")
        n = 10000
        lines = [
            "<!DOCTYPE NETSCAPE-Bookmark-file-1>\n",
            "<TITLE>Bookmarks</TITLE>\n",
            "<H1>Bookmarks</H1>\n",
            "<DL><p>\n",
            "  <DT><H3>Bulk</H3>\n",
            "  <DL><p>\n",
        ]
        for i in range(n):
            lines.append(f'    <DT><A HREF="https://example.com/{i}">L{i}</A>\n')
        lines.extend(["  </DL><p>\n", "</DL><p>\n"])
        with open(bulk_path, "w", encoding="utf-8") as f:
            f.writelines(lines)
        if os.path.getsize(bulk_path) >= 5 * 1024 * 1024:
            raise SystemExit("import_html(bulk) regression setup failed: bulk file exceeds 5MB")
        count, data = _run_import_path(bulk_path)
        if count != n + 1:
            print(count)
            raise SystemExit(f"import_html(bulk) regression failed: expected {n + 1}, got {count}")  # 2026-04-01 00:00 回归加固：大量条目导入不应丢失
        imported_root_keys = [k for k in data.keys() if k.startswith("已导入(HTML)")]
        if len(imported_root_keys) != 1:
            print(data)
            raise SystemExit(f"import_html(bulk) regression failed: expected root folder '已导入(HTML)', got {list(data.keys())}")

    project_root = PROJECT_ROOT
    sample_path = os.path.join(project_root, "bookmarks_test_DELL.html")
    if not os.path.exists(sample_path):
        raise SystemExit(f"sample bookmarks file not found: {sample_path}")
    count, data = _run_import_path(sample_path)
    if count <= 0:
        print(data)
        raise SystemExit(f"import_html(sample) regression failed: expected >0, got {count}")
    imported_root_keys = [k for k in data.keys() if k.startswith("已导入(HTML)")]
    if len(imported_root_keys) != 1:
        print(data)
        raise SystemExit(f"import_html(sample) regression failed: expected root folder '已导入(HTML)', got {list(data.keys())}")
    urls = _collect_urls(data)
    unsafe = [u for u in urls if isinstance(u, str) and u.strip().lower().startswith(("javascript:", "data:", "vbscript:", "#"))]
    if unsafe:
        raise SystemExit(f"import_html(sample) regression failed: unsafe urls were imported: {unsafe[:5]}")  # 2026-04-01 00:00 回归加固：真实样本导入不得包含危险协议
    max_depth = _max_folder_depth(data)
    if max_depth > 50:
        raise SystemExit(f"import_html(sample) regression failed: folder nesting too deep: {max_depth}")

    with tempfile.TemporaryDirectory() as td:
        gbk_path = os.path.join(td, "gbk_bookmarks.html")
        html_gbk = """<!DOCTYPE NETSCAPE-Bookmark-file-1>
<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=GBK">
<TITLE>书签</TITLE>
<H1>书签</H1>
<DL><p>
  <DT><H3>测试目录</H3>
  <DL><p>
    <DT><A HREF="https://example.com/cn">中文标题</A>
  </DL><p>
</DL><p>
"""
        with open(gbk_path, "wb") as f:
            f.write(html_gbk.encode("gbk", errors="replace"))
        count, data = _run_import_path(gbk_path)
        if count <= 0:
            print(data)
            raise SystemExit(f"import_html(gbk) regression failed: expected >0, got {count}")  # 2026-04-01 00:00 回归加固：非UTF-8输入不应导致导入失败
        imported_root_keys = [k for k in data.keys() if k.startswith("已导入(HTML)")]
        if len(imported_root_keys) != 1:
            print(data)
            raise SystemExit(f"import_html(gbk) regression failed: expected root folder '已导入(HTML)', got {list(data.keys())}")

    with tempfile.TemporaryDirectory() as td:
        dm = _DataManager()
        svc = ImportExportService(dm)
        count = svc.import_html(sample_path)
        if count <= 0:
            print(dm.data)
            raise SystemExit(f"import_html(sample->export) regression failed: expected >0, got {count}")  # 2026-04-01 00:00 回归加固：导入-导出链路应可闭环

        initial_urls = [u for u in _collect_urls(dm.data) if isinstance(u, str) and u.strip()]
        initial_unsafe = [u for u in initial_urls if u.strip().lower().startswith(("javascript:", "data:", "vbscript:", "#"))]
        if initial_unsafe:
            raise SystemExit(f"import_html(sample->export) regression failed: unsafe urls were imported: {initial_unsafe[:5]}")
        initial_url_count = len(initial_urls)
        if initial_url_count <= 0:
            raise SystemExit("import_html(sample->export) regression failed: expected at least 1 url")

        export_html_path = os.path.join(td, "exported.html")
        export_json_path = os.path.join(td, "exported.json")

        exported_html_count = svc.export_html(export_html_path)
        if exported_html_count <= 0 or not os.path.exists(export_html_path) or os.path.getsize(export_html_path) == 0:
            raise SystemExit("export_html regression failed: expected non-empty html output")  # 2026-04-01 00:00 回归加固：导出HTML必须产生非空文件

        exported_json_count = svc.export_json(export_json_path)
        if exported_json_count <= 0 or not os.path.exists(export_json_path) or os.path.getsize(export_json_path) == 0:
            raise SystemExit("export_json regression failed: expected non-empty json output")  # 2026-04-01 00:00 回归加固：导出JSON必须产生非空文件

        count2, data2 = _run_import_path(export_html_path)
        if count2 <= 0:
            print(data2)
            raise SystemExit(f"reimport(exported_html) regression failed: expected >0, got {count2}")  # 2026-04-01 00:00 回归加固：导出HTML应可再导入
        imported_root_keys = [k for k in data2.keys() if k.startswith("已导入(HTML)")]
        if len(imported_root_keys) != 1:
            print(data2)
            raise SystemExit(f"reimport(exported_html) regression failed: expected root folder '已导入(HTML)', got {list(data2.keys())}")  # 2026-04-01 00:00 回归加固：再导入根目录应一致
        urls2 = [u for u in _collect_urls(data2) if isinstance(u, str) and u.strip()]
        unsafe2 = [u for u in urls2 if u.strip().lower().startswith(("javascript:", "data:", "vbscript:", "#"))]
        if unsafe2:
            raise SystemExit(f"reimport(exported_html) regression failed: unsafe urls were imported: {unsafe2[:5]}")
        if len(urls2) != initial_url_count:
            raise SystemExit(f"reimport(exported_html) regression failed: url count changed ({initial_url_count} -> {len(urls2)})")

        with open(export_json_path, "r", encoding="utf-8") as f:
            exported_json = json.load(f)
        if not isinstance(exported_json, dict):
            raise SystemExit("export_json regression failed: expected dict at top level")  # 2026-04-01 00:00 回归加固：导出JSON顶层必须为对象

        dm3 = _DataManager()
        svc3 = ImportExportService(dm3)
        count3 = svc3.import_json(export_json_path)
        if count3 <= 0:
            print(dm3.data)
            raise SystemExit(f"import_json(exported_json) regression failed: expected >0, got {count3}")  # 2026-04-01 00:00 回归加固：导出JSON应可再导入
        imported_json_root_keys = [k for k in dm3.data.keys() if k.startswith("已导入(JSON)")]
        if len(imported_json_root_keys) != 1:
            print(dm3.data)
            raise SystemExit(f"import_json(exported_json) regression failed: expected root folder '已导入(JSON)', got {list(dm3.data.keys())}")  # 2026-04-01 00:00 回归加固：JSON再导入根目录应一致
        urls3 = [u for u in _collect_urls(dm3.data) if isinstance(u, str) and u.strip()]
        unsafe3 = [u for u in urls3 if u.strip().lower().startswith(("javascript:", "data:", "vbscript:", "#"))]
        if unsafe3:
            raise SystemExit(f"import_json(exported_json) regression failed: unsafe urls were imported: {unsafe3[:5]}")
        if len(urls3) != initial_url_count:
            raise SystemExit(f"import_json(exported_json) regression failed: url count changed ({initial_url_count} -> {len(urls3)})")

    with tempfile.TemporaryDirectory() as td:
        dm = _DataManager()
        svc = ImportExportService(dm)
        html_special_export = """<!DOCTYPE NETSCAPE-Bookmark-file-1>
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
  <DT><H3>F&amp;G</H3>
  <DL><p>
    <DT><A HREF="https://example.com/special">A&amp;B &lt;C&gt; &quot;D&quot; &#039;E&#039;</A>
  </DL><p>
</DL><p>
"""
        fp = os.path.join(td, "special_export.html")
        with open(fp, "w", encoding="utf-8") as f:
            f.write(html_special_export)
        count = svc.import_html(fp)
        if count != 2:
            print(dm.data)
            raise SystemExit(f"import_html(special_export) regression failed: expected 2, got {count}")

        export_html_path = os.path.join(td, "exported_special.html")
        exported_html_count = svc.export_html(export_html_path)
        if exported_html_count <= 0:
            raise SystemExit("export_html(special) regression failed: expected >0")  # 2026-04-01 00:00 回归加固：特殊字符导出应成功
        with open(export_html_path, "r", encoding="utf-8") as f:
            out = f.read()
        if "A&amp;B" not in out or "&lt;C&gt;" not in out:
            raise SystemExit("export_html(special) regression failed: expected escaped html entities in output")  # 2026-04-01 00:00 回归加固：导出HTML必须正确转义

        count2, data2 = _run_import_path(export_html_path)
        if count2 <= 0:
            print(data2)
            raise SystemExit(f"reimport(exported_special_html) regression failed: expected >0, got {count2}")
        names = _collect_item_names(data2)
        if "F&G" not in names:
            raise SystemExit("reimport(exported_special_html) regression failed: expected decoded folder name 'F&G'")  # 2026-04-01 00:00 回归加固：再导入应还原特殊字符

    with tempfile.TemporaryDirectory() as td:
        fp = os.path.join(td, "oversize.html")
        with open(fp, "wb") as f:
            f.write(b"x" * (5 * 1024 * 1024 + 1))
        count, data = _run_import_path(fp)
        if count != 0:
            print(data)
            raise SystemExit(f"import_html(oversize) regression failed: expected 0, got {count}")  # 2026-04-01 00:00 回归加固：超过5MB应拒绝导入


if __name__ == "__main__":
    main()
