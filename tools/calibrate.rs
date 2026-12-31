// SPDX-License-Identifier: GPL-2.0-or-later
// Offline advisor: no core FFI, dependencies, or automatic settings changes.
use std::{collections::BTreeMap, env, fs, process};
#[derive(Debug, Clone)]
struct Sample { hz: f64, nominal: f64, shortfall: u64 }
fn median(mut v: Vec<f64>) -> Option<f64> {
    v.retain(|x| x.is_finite());
    v.sort_by(|a,b| a.total_cmp(b));
    let n = v.len();
    if n == 0 { None } else if n % 2 == 1 { Some(v[n/2]) }
    else { Some(v[n/2-1]/2.0 + v[n/2]/2.0) }
}
fn analyze(s: &str) -> Result<String,String> {
    let mut lines = s.lines();
    if lines.next() != Some("case\trepeat\tstatus\tretro_run_hz\tnominal_core_hz\taudio_batch_shortfall_frames") {
        return Err("Unexpected TSV schema".into());
    }
    let mut groups: BTreeMap<&str,BTreeMap<u32,Option<Sample>>> = BTreeMap::new();
    for line in lines {
        let v: Vec<_> = line.split('\t').collect();
        if v.len()!=6 {return Err("Invalid TSV row".into());}
        let rep: u32 = v[1].parse().map_err(|_| "Invalid repeat")?;
        let sample = if v[2]=="measured_pending_visual_validation" {
            let hz: f64=v[3].parse().map_err(|_| "Invalid rate")?;
            let nominal: f64=v[4].parse().map_err(|_| "Invalid nominal rate")?;
            let shortfall: u64=v[5].parse().map_err(|_| "Invalid audio value")?;
            if !hz.is_finite() || hz<=0.0 || !nominal.is_finite() || nominal<=0.0 {
                return Err("Nonpositive/nonfinite rate".into());
            }
            Some(Sample{hz,nominal,shortfall})
        } else {None};
        if groups.entry(v[0]).or_default().insert(rep,sample).is_some() {return Err("Duplicate run".into());}
    }
    let mut out=String::new();
    for (name,runs) in &groups {
        let valid:Vec<_>=runs.values().filter_map(|x|x.as_ref()).collect();
        if let Some(m)=median(valid.iter().map(|x|x.hz).collect()) {
            out+=&format!("{name}: {:.2} calls/s, valid {}/{}\n",m,valid.len(),runs.len());
        }
    }
    if let (Some(base),Some(candidate))=(groups.get("next-internal-reference"),groups.get("retro64-optimized")) {
        let paired:Vec<f64>=candidate.iter().filter_map(|(k,c)| {
            let c=c.as_ref()?; let b=base.get(k)?.as_ref()?;
            Some((c.hz/b.hz-1.0)*100.0)
        }).collect();
        if let Some(m)=median(paired.clone()) {out+=&format!("Paired median change: {:+.2}% ({} pairs)\n",m,paired.len());}
        let enough=candidate.len()>=3 && paired.len()==candidate.len() && paired.len()==base.len();
        let headroom=candidate.values().all(|v|v.as_ref().map_or(false,|x|x.hz/x.nominal>=1.25 && x.shortfall==0));
        out+=if enough && headroom {"Recommendation: Equilibrado (provisional; verify realtime, visuals and audio).\n"}
             else {"Recommendation: investigate Desempenho/manual diagnostics; no automatic change.\n"};
    } else {out+="Two current comparison cases required for recommendation.\n";}
    Ok(out)
}
fn main() {
    let args:Vec<_>=env::args().collect();
    if args.len()!=2 {eprintln!("Usage: retro64-calibrate calibration.tsv");process::exit(2);}
    match fs::read_to_string(&args[1]).map_err(|e|e.to_string()).and_then(|s|analyze(&s)) {
        Ok(report)=>{
            println!("Logical CPUs: {:?}",std::thread::available_parallelism().map(|n|n.get()));
            #[cfg(target_arch="x86_64")]
            println!("SSE2: true; AVX2: {}",std::is_x86_feature_detected!("avx2"));
            print!("{report}");
        },
        Err(e)=>{eprintln!("{e}");process::exit(1);}
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    const H:&str="case\trepeat\tstatus\tretro_run_hz\tnominal_core_hz\taudio_batch_shortfall_frames\n";
    #[test] fn med(){assert_eq!(median(vec![4.,1.,2.,3.]),Some(2.5));}
    #[test] fn invalid(){assert!(analyze("x").is_err());assert!(analyze(&format!("{H}x\t1\tmeasured_pending_visual_validation\tNaN\t60\t0")).is_err());}
    #[test] fn comparison(){
        let mut s=H.to_owned();
        for i in 1..=3 {s+=&format!("next-internal-reference\t{i}\tmeasured_pending_visual_validation\t100\t60\t0\nretro64-optimized\t{i}\tmeasured_pending_visual_validation\t110\t60\t0\n");}
        let a=analyze(&s).unwrap();assert!(a.contains("+10.00%"));assert!(a.contains("Equilibrado"));
    }
}
