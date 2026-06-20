import React, { useState, useEffect, useCallback } from "react";

export function LiveStockTicker({ symbol, onPriceUpdate }) {
  const [price, setPrice] = useState(0);

  const handlePriceChange = (next) => {
    setPrice(next);
    onPriceUpdate(symbol, next);
  };

  useEffect(() => {
    const timer = setInterval(() => handlePriceChange(price + 1), 1000);
  }, []);

  const onTick = useCallback(() => {
    onPriceUpdate(symbol, price);
  }, []);

  return <div onClick={onTick}>{symbol}: {price}</div>;
}

export function App() {
  return <LiveStockTicker symbol="AAPL" onPriceUpdate={() => {}} />;
}
