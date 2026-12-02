/* Audience-aware health advice per AQI level (0 good … 4 hazardous),
   ported unchanged from the original front-end engine. */
export const ADVICE = {
  all: {
    label: ['Të gjithë', 'Everyone'], icon: 'solar:users-group-rounded-linear',
    txt: [
      ['Ajri është i pastër. Ditë e mirë për të qëndruar jashtë.', 'Air is clean. A good day to be outdoors.'],
      ['Cilësi e pranueshme. Nuk nevojitet asnjë masë e veçantë.', 'Acceptable quality. No special precautions needed.'],
      ['Kufizo qëndrimin e gjatë jashtë pranë rrugëve me trafik.', 'Limit long stays outdoors near busy roads.'],
      ['Shmang aktivitetin e gjatë jashtë. Mbyll dritaret nga rruga.', 'Avoid prolonged outdoor activity. Keep street-side windows closed.'],
      ['Qëndro brenda sa më shumë të jetë e mundur.', 'Stay indoors as much as possible.']
    ]
  },
  kids: {
    label: ['Fëmijë', 'Children'], icon: 'solar:balloon-linear',
    txt: [
      ['Lojë e lirë jashtë, pa kufizime.', 'Free outdoor play, no restrictions.'],
      ['Lojë jashtë është në rregull; preferoni parqet ndaj rrugëve.', 'Outdoor play is fine; prefer parks over roadsides.'],
      ['Shkurtoni kohën e lojës jashtë, sidomos në orët e trafikut.', 'Shorten outdoor play, especially at rush hour.'],
      ['Aktivitetet e shkollës jashtë duhen shtyrë.', 'Outdoor school activities should be postponed.'],
      ['Mbani fëmijët brenda dhe filtroni ajrin nëse mundeni.', 'Keep children indoors and filter the air if you can.']
    ]
  },
  old: {
    label: ['Të moshuar', 'Older adults'], icon: 'solar:user-heart-linear',
    txt: [
      ['Shëtitje e sigurt në çdo orë të ditës.', 'Walking is safe at any time of day.'],
      ['Ecja e zakonshme është e sigurt.', 'Your usual walk is safe.'],
      ['Zgjidhni orët e mëngjesit herët për shëtitjen.', 'Choose early morning for your walk.'],
      ['Shtyni shëtitjen; kontrolloni simptomat kardiake.', 'Postpone the walk; watch for cardiac symptoms.'],
      ['Mos dilni. Kontaktoni mjekun nëse ndiheni keq.', 'Do not go out. Contact your doctor if unwell.']
    ]
  },
  sport: {
    label: ['Sportistë', 'Athletes'], icon: 'solar:running-linear',
    txt: [
      ['Stërvitje intensive jashtë pa kufizime.', 'Intense outdoor training without limits.'],
      ['Stërvitja jashtë është në rregull.', 'Outdoor training is fine.'],
      ['Ulni intensitetin ose kaloni brenda.', 'Lower the intensity or move indoors.'],
      ['Stërvituni brenda - frymëmarrja e thellë shumëfishon ekspozimin.', 'Train indoors - deep breathing multiplies exposure.'],
      ['Anuloni stërvitjen jashtë.', 'Cancel outdoor training.']
    ]
  },
  asthma: {
    label: ['Astmatikë', 'Asthma & COPD'], icon: 'solar:jar-of-pills-linear',
    txt: [
      ['Pa rrezik shtesë sot.', 'No added risk today.'],
      ['Mbani inhalatorin me vete si zakonisht.', 'Carry your inhaler as usual.'],
      ['Mbani inhalatorin pranë; shmangni rrugët kryesore.', 'Keep your inhaler close; avoid main roads.'],
      ['Rrezik i lartë krizash. Qëndroni brenda dhe përdorni terapinë parandaluese.', 'High risk of attacks. Stay indoors and use preventive therapy.'],
      ['Rrezik shumë i lartë. Ndiqni planin e emergjencës.', 'Very high risk. Follow your emergency plan.']
    ]
  }
}
