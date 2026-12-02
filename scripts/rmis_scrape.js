// RMIS FMD vaccination dashboard extractor (session 127).
// Run with the built-in browser's javascript_tool on
// https://rmis.shinyapps.io/rmis-industry-allocated-fmd-vaccine-distribution-website/
// after the page has loaded (wait about 8 seconds). Before running, replace the two
// dates below with rmis_dashboard.json's "vaccine_as_at" and "cases_as_at".
// Returns compact JSON: headline cards, all tables, the cumulative delivery series
// after SINCE_DOSE, and only the outbreak log lines after SINCE_CASE.
const SINCE_DOSE = '2026-11-18', SINCE_CASE = '2026-10-29';
(() => {
  if (!(window.jQuery && jQuery.fn.DataTable) || document.querySelectorAll('table.dataTable[id^="DataTables_Table"]').length < 5
      || !document.getElementById('fmd_cumulative_cases_plot')?.data)
    return JSON.stringify({error: 'not ready: wait 10 seconds and run again'});
  const txt = id => (document.getElementById(id) || {}).innerText || '';
  const num = s => Number(String(s).replace(/[^\d]/g, ''));
  const byId = {};
  document.querySelectorAll('.shiny-bound-output table.dataTable[id^="DataTables_Table"]').forEach(t => {
    const out = t.closest('.shiny-bound-output'); if (out) byId[out.id] = t.id;
  });
  const dt = id => jQuery('#' + byId[id]).DataTable().rows({search: 'none'}).data().toArray();
  const kid = h => { const d = document.createElement('div'); d.innerHTML = h;
    return [...d.querySelectorAll('tbody tr')].map(r => [...r.cells].map(c => c.innerText.trim())); };
  const P = {'Eastern Cape':'EC','Free State':'FS','Gauteng':'GP','KwaZulu-Natal':'KZN','Limpopo':'LP','Mpumalanga':'MP','North West':'NW','Northern Cape':'NC','Western Cape':'WC'};
  const MO = {Jan:'01',Feb:'02',Mar:'03',Apr:'04',May:'05',Jun:'06',Jul:'07',Aug:'08',Sep:'09',Oct:'10',Nov:'11',Dec:'12'};
  const iso = s => { const [d, m, y] = s.split(' '); return `${y}-${MO[m]}-${d.padStart(2,'0')}`; };
  const sub = txt('fmd_subtype_case_counts');
  const sat = k => { const m = sub.match(new RegExp('([\\d ]+)\\s*' + k)); return m ? num(m[1]) : 0; };
  const O = {
    released: iso((document.body.innerText.match(/Released:\s*(\d{1,2} \w{3} \d{4})/) || [])[1] || ''),
    kpis: {reported_cases: num(txt('total_fmd_cases')), sat1: sat('SAT 1'), sat2: sat('SAT 2'), sat3: sat('SAT 3'),
      allocated_to_industry: num(txt('total_doses_received')), distributed_by_industry: num(txt('total_doses_distributed')),
      stud: num(txt('stud_doses')), commercial: num(txt('commercial_doses')), feedlot: num(txt('feedlot_doses')),
      dairy: num((document.body.innerText.match(/([\d ]+) Dairy/) || [])[1] || 0),
      vet_practices: num(txt('participating_vets')), vaccination_sites_gln: num(txt('distribution_sites'))},
    proc: dt('procurement_log_tbl'),
    prov: dt('province_total_tbl').map(r => ({p: r[1], d: r[2], m: kid(r[4]).map(k => [k[0], num(k[1])])})),
    cprov: dt('fmd_cases_province_tbl').map(r => ({p: r[1], t: r[2], s: kid(r[4]).map(k => [k[0], num(k[1])])})),
    ind: dt('industry_summary_tbl').map(r => ({p: r[1], d: r[2], k: kid(r[3]).map(k => [k[0], k[1], num(k[2])])})),
  };
  const c = document.getElementById('fmd_cumulative_cases_plot').data[1];
  O.cumdose = []; for (let i = 0; i < c.x.length; i++) if ((i == 0 || c.y[i] !== c.y[i-1]) && c.x[i] > SINCE_DOSE) O.cumdose.push([c.x[i], c.y[i]]);
  O.cumdose_last = [c.x[c.x.length-1], c.y[c.y.length-1]];
  const m = document.getElementById('sa_distribution_map').data.filter(d => /Dollvet|Biogenesis/.test(d.name));
  O.sites = m.map(d => { let del = 0; (d.hovertext||[]).forEach(t => { const x = t.match(/(\d[\d ]*) deliver/); if (x) del += num(x[1]); });
    return {name: d.name, sites: d.lat.length, deliveries: del}; });
  const log = dt('fmd_cumulative_detail_tbl');
  O.case_log_lines = log.length;
  O.case_log_new = log.map(r => [iso(r[0]), P[r[1]] || r[1], r[2], String(r[3]).replace('SAT ', ''), r[4], r[5]]).filter(r => r[0] > SINCE_CASE);
  return JSON.stringify(O);
})()
