# X post draft: first GPU compute job on the iPad Air 2 under Linux (2026-11-27)

Not posted. Martin posts X/Discord himself.

## Single post (about 270 characters)

Linux on an iPad Air 2 (A8X): the GPU now runs its first compute job.

Apple's GPU firmware boots, takes commands from the Linux driver, and an empty compute job runs to completion with no faults. Next: a kernel that writes to memory.

Open source, with @OrchardLinux: github.com/OrchardLinux/gpu

## If you want a short thread

1/ Linux on an iPad Air 2 (A8X): the GPU now runs its first compute job. An empty one, but the whole path works: firmware boot, command ring, job dispatch, completion, no faults.

2/ Two missing inputs blocked it for days: governor limits the firmware expects in its config, and its own page catalogue in the MMU root. Once both were in, the firmware consumed commands.

3/ Reverse engineering was offline: Apple's driver, public Mesa and OrchardLinux notes. No new hardware, one iPad, one hardware shot per boot, a watchdog resetting it when a step hangs.

4/ Next: a real kernel that stores a value to memory. Notes, tools and the J81 report are in the repo: github.com/OrchardLinux/gpu (a8x/)
