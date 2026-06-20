package pricing

// Weakness: 小写未导出函数也应被测试审计覆盖

func PublicPrice(cents int) int {
	if cents < 0 {
		return 0
	}
	return cents + fee(cents)
}

func fee(cents int) int {
	if cents > 10000 {
		return cents / 100
	}
	return 50
}
