from pypdf import __file__ as pypdf_file
from pypdf._cmap import _parse_embedded_cmap
from pypdf.generic import DecodedStreamObject

print("pypdf:", pypdf_file)


def make(data: bytes) -> DecodedStreamObject:
    stream = DecodedStreamObject()
    stream.set_data(data)
    return stream


cmap = b"""/CIDInit /ProcSet findresource begin
12 dict begin
begincmap
1 begincodespacerange
<0000> <FFFF>
endcodespacerange
1 begincidrange
<0000> <FFFF> 0
endcidrange
endcmap
CMapName currentdict /CMap defineresource pop
end
end"""
print("cidrange:", _parse_embedded_cmap(make(cmap)))

cidchar = cmap.replace(
    b"1 begincidrange\n<0000> <FFFF> 0\nendcidrange",
    b"1 begincidchar\n<0041> 5\nendcidchar",
)
print("cidchar:", _parse_embedded_cmap(make(cidchar)))

missing_end = (
    b"1 begincodespacerange\n<0000> <FFFF>\n"
    b"1 beginbfchar\n<41> <0041>\nendbfchar"
)
print("missing endcodespacerange:", _parse_embedded_cmap(make(missing_end)))

usecmap = (
    b"1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
    b"/Adobe-Identity-UCS usecmap\n"
    b"1 beginbfchar\n<41> <0041>\nendbfchar"
)
print("usecmap operator:", _parse_embedded_cmap(make(usecmap)))
