# Follow-up benchmark of the 255-hit model

After the main comparison, the requested follow-up opens the five date groups in reserve.json for the 47-coefficient storm_model.json alone. Keep the 2020 reserve and future data separate. The expanded model stays out. No fitting, threshold search, calibration changes or live changes. These dates appeared in the original storm study, so this is a separate slice of known history.

Use the 10,000 point-day threshold saved in v1_reference.json from the previous 223 dates as the primary operating point. Do not select 10,000 alerts again on a much smaller sample. Also show the model's original median-positive threshold and its development volume-matched threshold. Count hits at the correct hour and false point-days, summarize calibration and report the existing route rule. Use archived forecasts and additional station readings as evaluation strata only. They are outside the model's original input schema.

Each eligible point is scored at the top of the hour for the next 60 minutes. Exclude already-closed points. An eligible closure report is a county status event, not a confirmed physical inundation. Report the 15-minute delayed issuance check separately.
