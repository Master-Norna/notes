# Python side of the large-integer JSON story: json.loads keeps exact ints,
# float() loses them. ASCII only.
import json

big = '{"id": 1234567890123456789, "n": 9007199254740993, "over": 12345678901234567890}'
o = json.loads(big)
print("json.loads:", o)
print("types:", {k: type(v).__name__ for k, v in o.items()})
print("exact:", o["id"] == 1234567890123456789, o["n"] == 9007199254740993)

# what a double gives you
print("float(id):", float(1234567890123456789))
print("float(id) == id ?", float(1234567890123456789) == 1234567890123456789)

# JS-side analogue: Number.MAX_SAFE_INTEGER = 2^53-1
print("2**53-1 =", 2**53 - 1, "  2**53 =", 2**53)

# dump side: json.dumps writes ints exactly
print("dumps:", json.dumps({"id": 1234567890123456789}))