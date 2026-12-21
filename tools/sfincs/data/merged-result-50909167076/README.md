# Merged model comparison run 50909167076

One SFINCS case for all eight routes (`../all-route-ready-v3/merged-native-case-v1`, 1,300,493 cells, 22 stream inflows at 17 points) on the frozen November 1, 2026 inputs. Solver finished in 5,728 seconds with 4 threads; all 57 frames through November 2 07:00 UTC. The three separate models took 3,355 s (northern), 3,613 s (Picture Rocks) and 1,987 s (Gates) with 2 threads.

Road points were read with `inspect_route_result.py` and the same road list as the three models' results. All 27,474 samples of the three models were matched to the same cell in this run.

## Result: not equivalent on the Santa Cruz River

- Picture Rocks and Gates Pass points: 99.5% of samples within 1 cm; largest difference 0.06 m.
- Northern model points: 25 of 138 differ by more than 5 cm at their peak, all on the Santa Cruz River (Avra Valley Road, Sanders Road, Trico-Marana Road). Example: Avra Valley Road peak 1.86 m in the northern model, 0.77 m here, 0.78 m in the Picture Rocks model at the same point.
- Cause of the difference in input: the northern model is fed the river's flow (peak 68.9 m3/s, 2.49 million m3) 3.4 km upstream of Avra Valley Road. This model, like the Picture Rocks model, is fed the river (peak 62.2 m3/s, 2.74 million m3) about 8 km further upstream and carries it down itself. Why less water reaches the crossings that way within the run has not been determined.

This run is a comparison only. It is not used by the live run or the app.
