-- KukuData migration 06 — meat prices for Layers and Kienyeji are farmer-entered
--
-- Both are sold for meat (kienyeji throughout, layers as spent hens at the end
-- of their laying cycle), but at prices that vary far too much by buyer,
-- season, and whether the bird is sold whole or by weight for a national
-- average to be useful. A wrong default is worse than a blank: it silently
-- inflates revenue figures a farmer might act on.
--
-- Broiler meat pricing is left alone — it's far more standardised at farm gate.
--
-- Only clears the specific values that were seeded as defaults, so if you have
-- already entered a real price for a batch, it is preserved.

update flocks set meat_price_per_kg = 0
where breed_type = 'Layers' and meat_price_per_kg = 400;

update flocks set meat_price_per_kg = 0
where breed_type = 'Kienyeji' and meat_price_per_kg = 500;
