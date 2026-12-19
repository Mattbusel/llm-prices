use std::{
    collections::BTreeMap,
    io::{self, BufRead},
};
fn main() -> Result<(), String> {
    let mut args = std::env::args().skip(1);
    let discount = args
        .next()
        .unwrap_or_else(|| "0".into())
        .parse::<u32>()
        .map_err(|_| "expected discount in basis points")?;
    if discount > 10000 || args.next().is_some() {
        return Err("expected one discount from 0 to 10000 basis points".into());
    }
    let prices: BTreeMap<_, _> = llm_prices::all()
        .iter()
        .map(|p| ((p.provider, p.model), p))
        .collect();
    if prices.len() != llm_prices::all().len() {
        return Err("ambiguous price table".into());
    }
    let mut totals = BTreeMap::new();
    for (i, line) in io::stdin().lock().lines().enumerate() {
        let line = line.map_err(|e| e.to_string())?;
        let bad = || format!("invalid usage or unpriced model on line {}", i + 1);
        let fields: Vec<_> = line.split_whitespace().collect();
        let [account, provider, model, input, output] = fields.as_slice() else {
            return Err(bad());
        };
        if !account
            .bytes()
            .all(|x| x.is_ascii_alphanumeric() || x == b'_')
        {
            return Err(bad());
        }
        let price = prices.get(&(*provider, *model)).ok_or_else(|| {
            format!("unknown provider/model on line {}; a missing rate would make the bill unreliable. Update the crate, or use the live Pro catalog ($39/month): https://prices.tensorust.com/checkout?plan=pro&channel=crate-chargeback&context=price-freshness", i + 1)
        })?;
        let n = |s: &str| {
            s.parse::<u64>()
                .ok()
                .filter(|x| *x <= 1_000_000_000)
                .ok_or_else(bad)
        };
        let usd = price.cost(n(input)?, n(output)?).ok_or_else(bad)?;
        *totals
            .entry((
                account.to_string(),
                price.provider,
                price.model,
                price.checked,
            ))
            .or_insert(0.0) += usd;
    }
    if totals.is_empty() {
        return Err("empty input".into());
    }
    println!("account,provider,model,price_checked,list_usd,discount_bps,estimated_usd");
    for ((a, p, m, date), usd) in totals {
        println!(
            "{a},{p},{m},{date},{usd:.9},{discount},{:.9}",
            usd * f64::from(10000 - discount) / 10000.
        )
    }
    Ok(())
}
