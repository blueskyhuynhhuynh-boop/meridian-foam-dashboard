export function project(products, fixedCost, changes = {}) {
  let volume = 0, revenue = 0, contribution = 0;
  const lines = products.map(product => {
    const price = changes[product.code] ?? product.price;
    if (!Number.isFinite(price) || price <= 0) throw new Error("Price must be positive.");
    const quantity = product.volume * Math.max(0, 1 + product.response * (price / product.price - 1));
    const margin = price - product.cost;
    const baseContribution = product.volume * (product.price - product.cost);
    const lossLimit = price > product.price && margin > 0 && product.volume > 0 && baseContribution >= 0
      ? Math.max(0, product.volume - baseContribution / margin) : null;
    volume += quantity;
    revenue += quantity * price;
    contribution += quantity * margin;
    return {code:product.code, quantity, lossLimit};
  });
  return {volume, revenue, profit:contribution - fixedCost, lines};
}
