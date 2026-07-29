# `aspire-battle`

(Obviously not written by me)

Who's stealing my resource?

<img width="602" height="619" alt="Screenshot 2026-07-29 at 11 33 08 AM" src="https://github.com/user-attachments/assets/e9a42352-482c-4153-978c-bcf10bc3c113" />

A tiny PBS helper that shows which other jobs are sharing your nodes, and whether any of them span multiple nodes (so you can guess how noisy your neighbors are).

## Why

On shared DGX nodes, your job's NVLink transfers aren't really the problem — the NVSwitch fabric is non-blocking for disjoint GPU sets. But concurrent runners on the same node still interfere in ways that matter for profiling:

- **NIC contention** — GPUDirect RDMA traffic shares the ConnectX NICs on each PCIe switch. A neighbor hammering the same NIC skews your bandwidth numbers.
- **PCIe / NUMA pressure** — dataloaders, H2D copies, page cache activity all cross the same root complexes.
- **CPU jitter** — neighbor processes on the same socket steal cores, cache, and memory bandwidth.

If you're running microbenchmarks or a profiler run and the numbers look weird, check who else is on the node first.

This tool doesn't give you a definitive answer — it just tells you at a glance whether the node is quiet or crowded, and whether any of the neighbors are big multi-node jobs (which tend to be the noisier ones).

## Usage

```bash
./battle.py <jobid>
```

Example:

```bash
./battle.py 198215.pbs111
```

Reads `pbsnodes -a` once, finds the nodes your job runs on, and draws a box per node showing every co-tenant, their slot count, and whether they span other nodes.

## Reading the output

- **green box** — one of your nodes
- **gray box** — a "linked" node where a multi-node neighbor also has slots (context, not yours)
- **[you]** — your job
- **[linked]** — a job that spans multiple nodes (touches yours + others)
- **[other]** — a single-node neighbor

## Customizing the avatar

Paste any ASCII art into the `AVATAR = r"""..."""` block at the top of `battle.py`. If it's larger than `MAX_AV_W` / `MAX_AV_H` it gets stride-downsampled to fit — small chunky art works better than fine line-art.

## Caveats

- `pbsnodes` is up to ~45s stale for load metrics, but job start/end events are pushed immediately, so co-tenancy is essentially real-time.
- Only shows what PBS thinks is running. Doesn't tell you which GPU indices each job actually holds — for that you'd need cgroup / `nvidia-smi` access on the node itself.
- This is a quick sanity check, not a profiling tool. If neighbors matter for your measurement, request `-l place=excl` and get the whole node.
