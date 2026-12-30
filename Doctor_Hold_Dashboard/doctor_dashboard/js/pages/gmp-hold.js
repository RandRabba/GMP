// GMP Critical Glucose Hold (scope decision D1 = (b), 2026-12-28). gmp-hold.html lists the doctor's patients;
// gmp-hold.html?id=N opens one patient: the active hold, its information, the hold history, and - only while a
// hold is active - the documented clearance after the doctor's evaluation. Nothing else (no assessment, no plans).
// Two separate backends, each through its own authenticated API (no database access):
//   System Backend  GET /patients/{id}/patient-info  (read only: the patient's account id, patient_uid)
//   GMP Backend     the hold, hold history and clearance (js/data/gmp-clinician.js); GMP checks the doctor-patient link
// No approval of plans, replacements, nutrition targets, allergies or dietary restrictions exists on this page.
import { mount } from '../ui/layout.js';
import { t } from '../core/i18n.js';
import { $, qint } from '../core/dom.js';
import { getPatients } from '../data/api.js';
import { patientErrorKind, patientUid } from '../data/gmp-hold-patient.js';
import { GMP_CONFIGURED, getHold, clearHold, gmpErrorKind } from '../data/gmp-clinician.js';
import { gmpHoldHtml, gmpNotConfiguredHtml, gmpErrorHtml, resultHtml, patientListHtml } from '../ui/gmp-hold-ui.js';

const pid = qint('id');
const heading = t('gh.title');
const loading = `<div class="ld skel-on" role="status" aria-live="polite" aria-busy="true"><div class="ld-bar"></div><span class="ld-t">${t('ui.loading')}</span></div>`;

if (!pid) {
  await mount({ page: 'gmphold', title: heading, heading, sub: t('gh.sub') }, `<div id="gh-root">${loading}</div>`);
  try { $('#gh-root').innerHTML = patientListHtml(await getPatients()); }
  catch (e) { $('#gh-root').innerHTML = gmpErrorHtml('patients'); }
} else {
  await mount({ page: 'gmphold', title: heading, heading, sub: t('gh.sub') },
    `<div id="gh-msg"></div><div class="panel cr-sec" id="gh-root">${loading}</div>`);
  const say = html => { const m = $('#gh-msg'); if (m) m.innerHTML = html; };
  let uid = null;
  // typed: the reference of a clearance that did not succeed; it is kept so the doctor does not write it again. The
  // evaluation must always be confirmed anew.
  async function load(typed = '') {
    const box = $('#gh-root');
    if (!GMP_CONFIGURED()) { box.innerHTML = gmpNotConfiguredHtml(); return; }
    try { uid = uid ?? await patientUid(pid); }
    catch (e) { box.innerHTML = gmpErrorHtml(patientErrorKind(e)); return; }
    if (!uid) { box.innerHTML = gmpErrorHtml('no_uid'); return; }
    try {
      box.innerHTML = gmpHoldHtml(await getHold(uid));
    } catch (e) { box.innerHTML = gmpErrorHtml(gmpErrorKind(e), e?.detail); return; }
    const f = $('#gh-clear');
    if (f && typed) f.elements.reference.value = typed;
    if (f) f.onsubmit = async ev => {
      ev.preventDefault();
      if (!f.elements.evaluated.checked) { say(gmpErrorHtml('evaluation_required')); return; }
      const ref = f.elements.reference.value.trim();
      if (ref.length < 3) { say(gmpErrorHtml('reference_required')); f.elements.reference.focus(); return; }
      if (!confirm(t('gh.clear_q'))) return;
      f.querySelector('[type=submit]').disabled = true;
      let failed = false;
      try { await clearHold(uid, ref); say(resultHtml('ok', 'gh.cleared')); }
      catch (e) { failed = true; say(gmpErrorHtml(gmpErrorKind(e), e?.detail)); }
      load(failed ? ref : '');
    };
  }
  await load();
}
