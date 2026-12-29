async def extract(path):
    from winrt.windows.data.pdf import PdfDocument,PdfPageRenderOptions
    from winrt.windows.storage.streams import InMemoryRandomAccessStream
    from winrt.windows.storage import StorageFile
    from winrt.windows.graphics.imaging import BitmapDecoder
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.globalization import Language
    engine=OcrEngine.try_create_from_language(Language("zh-Hans-CN")) or OcrEngine.try_create_from_user_profile_languages()
    doc=await PdfDocument.load_from_file_async(await StorageFile.get_file_from_path_async(str(path)))
    texts=[]
    for i in range(min(doc.page_count,2)):
        page=doc.get_page(i)
        stream=InMemoryRandomAccessStream()
        try:
            opt=PdfPageRenderOptions()
            scale=1800/max(page.size.width,page.size.height)
            opt.destination_width=max(1,round(page.size.width*scale))
            opt.destination_height=max(1,round(page.size.height*scale))
            await page.render_to_stream_async(stream,opt)
            stream.seek(0)
            decoder=await BitmapDecoder.create_async(stream)
            bitmap=await decoder.get_software_bitmap_async()
            result=await engine.recognize_async(bitmap)
            texts.append(result.text[:2000])
            bitmap.close()
        finally:
            stream.close()
            page.close()
    return "".join(texts).replace(" ","")

if __name__=="__main__":
    import asyncio,sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"lib"))
    sys.stdout.buffer.write(asyncio.run(extract(Path(sys.argv[1]))).encode("utf8"))

