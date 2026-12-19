
def calculate_gold(gold):
    price = 110
    total = gold * price
    return total


print("GOLD SHOP")
print("1 Gold = 110 so'm")

gold = int(input("Gold miqdorini kiriting: "))

if gold > 0:
    total = calculate_gold(gold)
    print(f"Jami: {total:,} so'm")
else:
    print("Gold miqdori noto'g'ri!")
