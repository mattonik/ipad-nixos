// Request 62: decompile the functions at the addresses listed in a text file (one hex address per line,
// '#' comments allowed) into OUTDIR/<entry>.c. Our own script; output is private (Apple-derived).
// headless: analyzeHeadless PROJDIR NAME -process FILE -noanalysis -scriptPath DIR -postScript DumpFunctions.java OUTDIR LIST
//@category J81
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import java.io.File;
import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Paths;

public class DumpFunctions extends GhidraScript {
	@Override
	public void run() throws Exception {
		String[] a = getScriptArgs();
		File out = new File(a[0]);
		out.mkdirs();
		DecompInterface d = new DecompInterface();
		d.openProgram(currentProgram);
		for (String l : Files.readAllLines(Paths.get(a[1]))) {
			l = l.split("#")[0].trim();
			if (l.isEmpty())
				continue;
			Address ad = toAddr(l.split("\\s+")[0]);
			disassemble(ad);
			Function f = getFunctionContaining(ad);
			if (f == null)
				f = createFunction(ad, null);
			if (f == null) {
				println("no function at " + l);
				continue;
			}
			DecompileResults r = d.decompileFunction(f, 300, monitor);
			String c = r.decompileCompleted() ? r.getDecompiledFunction().getC()
					: "/* decompile failed: " + r.getErrorMessage() + " */\n";
			try (PrintWriter w = new PrintWriter(new File(out, f.getEntryPoint() + ".c"))) {
				w.print("/* " + l + " -> " + f.getName() + " */\n" + c);
			}
			println("wrote " + f.getEntryPoint() + " " + f.getName());
		}
		d.dispose();
	}
}
