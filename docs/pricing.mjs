export function project(products, fixedCost, changes = {}) {
  let volume = 0, revenue = 0, contribution = 0;
  const lines = products.map(product => {
    const price = changes[product.code] ?? product.price;
    if (!Number.isFinite(price) || price <= 0) throw new Error("Price must be positive.");
    const quantity = product.volume * Math.max(0, 1 + product.response * (price / product.price - 1));
    const margin = price - product.cost;
    const baseContribution = product.volume * (product.price - product.cost);
    const required = margin > 0 && product.volume > 0 && baseContribution > 0 ? baseContribution / margin : null;
    const lossLimit = price > product.price && margin > 0 && product.volume > 0 && baseContribution >= 0
      ? Math.max(0, product.volume - baseContribution / margin) : null;
    const lineContribution = quantity * margin;
    volume += quantity;
    revenue += quantity * price;
    contribution += lineContribution;
    return {...product, basePrice:product.price, price, quantity, margin, required, lossLimit,
      contribution:lineContribution, delta:lineContribution - baseContribution};
  });
  const profit = contribution - fixedCost;
  return {volume, revenue, profit, operatingMargin:revenue > 0 ? 100*profit/revenue : null, lines};
}

// Include the full demand-positive range, the flat zero-demand tail and both exact markers.
export function sensitivity(data, changes, product) {
  const current = changes[product.code] ?? product.price;
  const cutoff = product.response < 0 ? product.price*(1-1/product.response) : product.price*2;
  const max = Math.max(Math.ceil(cutoff*1.05*100)/100, current, product.price);
  const prices = new Set([0.01, max, current, product.price]);
  for (let i=1; i<32; i++) prices.add(Math.max(.01,Math.round((.01+(max-.01)*i/32)*100)/100));
  return [...prices].sort((a,b)=>a-b).map(price => ({
    price, profit:project(data.products,data.fixedCost,{...changes,[product.code]:price}).profit
  }));
}
