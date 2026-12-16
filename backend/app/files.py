import csv
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from fastapi import HTTPException, UploadFile
from fastapi.responses import Response
from openpyxl import load_workbook


def csv_file(filename, columns, data):
    def safe(value):
        if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@', '\t', '\r')):
            return "'" + value
        return value

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(columns.values())
    writer.writerows([safe(item.get(key)) for key in columns] for item in data)
    return Response(output.getvalue().encode('utf-8-sig'), media_type='text/csv',
                    headers={'Content-Disposition': f'attachment; filename="{filename}"'})


def read_table(file: UploadFile, required):
    data = file.file.read(4_000_001)
    if len(data) > 4_000_000:
        raise HTTPException(413, '上传文件不能超过 4 MB')
    ext = Path(file.filename or '').suffix.lower()
    try:
        if ext == '.xlsx':
            with ZipFile(BytesIO(data)) as archive:
                if sum(part.file_size for part in archive.infolist()) > 20_000_000:
                    raise HTTPException(413, 'Excel 解压后超过 20 MB')
            workbook = load_workbook(BytesIO(data), read_only=True, data_only=True, keep_links=False)
            try:
                sheet = workbook.active
                if not sheet or (sheet.max_column or 0) > 40:
                    raise ValueError('Excel 工作表列数无效')
                iterator = sheet.iter_rows(values_only=True)
                result = parse_rows(iterator, required)
            finally:
                workbook.close()
            return result
        if ext == '.csv':
            return parse_rows(csv.reader(StringIO(data.decode('utf-8-sig'))), required)
    except (BadZipFile, ValueError, KeyError, UnicodeError, csv.Error) as exc:
        raise HTTPException(422, '无法读取表格，请检查文件格式和列名') from exc
    raise HTTPException(422, '请选择 .xlsx 或 UTF-8 CSV 文件')


def parse_rows(iterator, required):
    titles = [str(x or '').strip() for x in next(iterator, ())]
    if not set(required).issubset(titles):
        raise HTTPException(422, f"必须包含列：{'、'.join(required)}")
    records = []
    for index, values in enumerate(iterator, start=2):
        if index > 501:
            raise HTTPException(422, '单次最多导入 500 行')
        if any(x is not None and x != '' for x in values):
            records.append((index, dict(zip(titles, values))))
    if not records:
        raise HTTPException(422, '文件中没有数据行')
    return records
