// Auto-generated >5000 LOC TypeScript fixture for boundary & budget slicing tests
export interface LargeStateRegistry {
  paused: boolean;
  totalProcessed: bigint;
  operator: string;
}

export function createLargeRegistry(operator: string): LargeStateRegistry {
  return { paused: false, totalProcessed: 0n, operator };
}

export function recoverLargeState(reg: LargeStateRegistry, caller: string): bigint {
  if (caller !== reg.operator) {
    throw new Error('unauthorized operator');
  }
  const drained = reg.totalProcessed;
  reg.totalProcessed = 0n;
  return drained;
}

export function largeHandler000(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 000');
  }
  const next = reg.totalProcessed + delta + 0n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler001(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 001');
  }
  const next = reg.totalProcessed + delta + 1n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler002(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 002');
  }
  const next = reg.totalProcessed + delta + 2n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler003(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 003');
  }
  const next = reg.totalProcessed + delta + 3n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler004(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 004');
  }
  const next = reg.totalProcessed + delta + 4n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler005(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 005');
  }
  const next = reg.totalProcessed + delta + 5n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler006(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 006');
  }
  const next = reg.totalProcessed + delta + 6n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler007(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 007');
  }
  const next = reg.totalProcessed + delta + 7n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler008(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 008');
  }
  const next = reg.totalProcessed + delta + 8n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler009(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 009');
  }
  const next = reg.totalProcessed + delta + 9n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler010(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 010');
  }
  const next = reg.totalProcessed + delta + 10n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler011(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 011');
  }
  const next = reg.totalProcessed + delta + 11n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler012(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 012');
  }
  const next = reg.totalProcessed + delta + 12n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler013(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 013');
  }
  const next = reg.totalProcessed + delta + 13n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler014(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 014');
  }
  const next = reg.totalProcessed + delta + 14n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler015(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 015');
  }
  const next = reg.totalProcessed + delta + 15n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler016(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 016');
  }
  const next = reg.totalProcessed + delta + 16n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler017(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 017');
  }
  const next = reg.totalProcessed + delta + 17n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler018(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 018');
  }
  const next = reg.totalProcessed + delta + 18n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler019(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 019');
  }
  const next = reg.totalProcessed + delta + 19n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler020(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 020');
  }
  const next = reg.totalProcessed + delta + 20n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler021(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 021');
  }
  const next = reg.totalProcessed + delta + 21n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler022(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 022');
  }
  const next = reg.totalProcessed + delta + 22n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler023(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 023');
  }
  const next = reg.totalProcessed + delta + 23n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler024(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 024');
  }
  const next = reg.totalProcessed + delta + 24n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler025(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 025');
  }
  const next = reg.totalProcessed + delta + 25n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler026(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 026');
  }
  const next = reg.totalProcessed + delta + 26n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler027(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 027');
  }
  const next = reg.totalProcessed + delta + 27n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler028(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 028');
  }
  const next = reg.totalProcessed + delta + 28n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler029(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 029');
  }
  const next = reg.totalProcessed + delta + 29n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler030(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 030');
  }
  const next = reg.totalProcessed + delta + 30n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler031(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 031');
  }
  const next = reg.totalProcessed + delta + 31n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler032(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 032');
  }
  const next = reg.totalProcessed + delta + 32n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler033(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 033');
  }
  const next = reg.totalProcessed + delta + 33n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler034(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 034');
  }
  const next = reg.totalProcessed + delta + 34n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler035(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 035');
  }
  const next = reg.totalProcessed + delta + 35n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler036(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 036');
  }
  const next = reg.totalProcessed + delta + 36n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler037(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 037');
  }
  const next = reg.totalProcessed + delta + 37n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler038(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 038');
  }
  const next = reg.totalProcessed + delta + 38n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler039(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 039');
  }
  const next = reg.totalProcessed + delta + 39n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler040(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 040');
  }
  const next = reg.totalProcessed + delta + 40n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler041(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 041');
  }
  const next = reg.totalProcessed + delta + 41n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler042(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 042');
  }
  const next = reg.totalProcessed + delta + 42n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler043(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 043');
  }
  const next = reg.totalProcessed + delta + 43n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler044(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 044');
  }
  const next = reg.totalProcessed + delta + 44n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler045(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 045');
  }
  const next = reg.totalProcessed + delta + 45n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler046(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 046');
  }
  const next = reg.totalProcessed + delta + 46n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler047(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 047');
  }
  const next = reg.totalProcessed + delta + 47n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler048(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 048');
  }
  const next = reg.totalProcessed + delta + 48n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler049(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 049');
  }
  const next = reg.totalProcessed + delta + 49n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler050(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 050');
  }
  const next = reg.totalProcessed + delta + 50n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler051(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 051');
  }
  const next = reg.totalProcessed + delta + 51n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler052(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 052');
  }
  const next = reg.totalProcessed + delta + 52n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler053(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 053');
  }
  const next = reg.totalProcessed + delta + 53n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler054(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 054');
  }
  const next = reg.totalProcessed + delta + 54n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler055(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 055');
  }
  const next = reg.totalProcessed + delta + 55n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler056(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 056');
  }
  const next = reg.totalProcessed + delta + 56n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler057(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 057');
  }
  const next = reg.totalProcessed + delta + 57n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler058(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 058');
  }
  const next = reg.totalProcessed + delta + 58n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler059(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 059');
  }
  const next = reg.totalProcessed + delta + 59n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler060(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 060');
  }
  const next = reg.totalProcessed + delta + 60n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler061(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 061');
  }
  const next = reg.totalProcessed + delta + 61n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler062(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 062');
  }
  const next = reg.totalProcessed + delta + 62n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler063(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 063');
  }
  const next = reg.totalProcessed + delta + 63n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler064(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 064');
  }
  const next = reg.totalProcessed + delta + 64n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler065(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 065');
  }
  const next = reg.totalProcessed + delta + 65n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler066(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 066');
  }
  const next = reg.totalProcessed + delta + 66n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler067(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 067');
  }
  const next = reg.totalProcessed + delta + 67n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler068(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 068');
  }
  const next = reg.totalProcessed + delta + 68n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler069(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 069');
  }
  const next = reg.totalProcessed + delta + 69n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler070(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 070');
  }
  const next = reg.totalProcessed + delta + 70n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler071(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 071');
  }
  const next = reg.totalProcessed + delta + 71n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler072(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 072');
  }
  const next = reg.totalProcessed + delta + 72n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler073(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 073');
  }
  const next = reg.totalProcessed + delta + 73n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler074(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 074');
  }
  const next = reg.totalProcessed + delta + 74n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler075(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 075');
  }
  const next = reg.totalProcessed + delta + 75n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler076(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 076');
  }
  const next = reg.totalProcessed + delta + 76n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler077(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 077');
  }
  const next = reg.totalProcessed + delta + 77n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler078(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 078');
  }
  const next = reg.totalProcessed + delta + 78n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler079(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 079');
  }
  const next = reg.totalProcessed + delta + 79n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler080(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 080');
  }
  const next = reg.totalProcessed + delta + 80n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler081(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 081');
  }
  const next = reg.totalProcessed + delta + 81n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler082(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 082');
  }
  const next = reg.totalProcessed + delta + 82n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler083(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 083');
  }
  const next = reg.totalProcessed + delta + 83n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler084(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 084');
  }
  const next = reg.totalProcessed + delta + 84n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler085(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 085');
  }
  const next = reg.totalProcessed + delta + 85n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler086(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 086');
  }
  const next = reg.totalProcessed + delta + 86n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler087(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 087');
  }
  const next = reg.totalProcessed + delta + 87n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler088(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 088');
  }
  const next = reg.totalProcessed + delta + 88n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler089(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 089');
  }
  const next = reg.totalProcessed + delta + 89n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler090(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 090');
  }
  const next = reg.totalProcessed + delta + 90n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler091(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 091');
  }
  const next = reg.totalProcessed + delta + 91n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler092(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 092');
  }
  const next = reg.totalProcessed + delta + 92n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler093(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 093');
  }
  const next = reg.totalProcessed + delta + 93n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler094(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 094');
  }
  const next = reg.totalProcessed + delta + 94n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler095(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 095');
  }
  const next = reg.totalProcessed + delta + 95n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler096(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 096');
  }
  const next = reg.totalProcessed + delta + 96n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler097(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 097');
  }
  const next = reg.totalProcessed + delta + 97n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler098(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 098');
  }
  const next = reg.totalProcessed + delta + 98n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler099(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 099');
  }
  const next = reg.totalProcessed + delta + 99n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler100(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 100');
  }
  const next = reg.totalProcessed + delta + 100n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler101(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 101');
  }
  const next = reg.totalProcessed + delta + 101n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler102(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 102');
  }
  const next = reg.totalProcessed + delta + 102n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler103(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 103');
  }
  const next = reg.totalProcessed + delta + 103n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler104(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 104');
  }
  const next = reg.totalProcessed + delta + 104n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler105(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 105');
  }
  const next = reg.totalProcessed + delta + 105n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler106(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 106');
  }
  const next = reg.totalProcessed + delta + 106n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler107(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 107');
  }
  const next = reg.totalProcessed + delta + 107n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler108(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 108');
  }
  const next = reg.totalProcessed + delta + 108n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler109(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 109');
  }
  const next = reg.totalProcessed + delta + 109n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler110(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 110');
  }
  const next = reg.totalProcessed + delta + 110n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler111(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 111');
  }
  const next = reg.totalProcessed + delta + 111n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler112(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 112');
  }
  const next = reg.totalProcessed + delta + 112n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler113(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 113');
  }
  const next = reg.totalProcessed + delta + 113n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler114(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 114');
  }
  const next = reg.totalProcessed + delta + 114n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler115(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 115');
  }
  const next = reg.totalProcessed + delta + 115n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler116(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 116');
  }
  const next = reg.totalProcessed + delta + 116n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler117(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 117');
  }
  const next = reg.totalProcessed + delta + 117n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler118(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 118');
  }
  const next = reg.totalProcessed + delta + 118n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler119(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 119');
  }
  const next = reg.totalProcessed + delta + 119n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler120(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 120');
  }
  const next = reg.totalProcessed + delta + 120n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler121(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 121');
  }
  const next = reg.totalProcessed + delta + 121n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler122(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 122');
  }
  const next = reg.totalProcessed + delta + 122n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler123(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 123');
  }
  const next = reg.totalProcessed + delta + 123n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler124(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 124');
  }
  const next = reg.totalProcessed + delta + 124n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler125(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 125');
  }
  const next = reg.totalProcessed + delta + 125n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler126(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 126');
  }
  const next = reg.totalProcessed + delta + 126n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler127(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 127');
  }
  const next = reg.totalProcessed + delta + 127n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler128(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 128');
  }
  const next = reg.totalProcessed + delta + 128n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler129(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 129');
  }
  const next = reg.totalProcessed + delta + 129n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler130(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 130');
  }
  const next = reg.totalProcessed + delta + 130n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler131(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 131');
  }
  const next = reg.totalProcessed + delta + 131n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler132(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 132');
  }
  const next = reg.totalProcessed + delta + 132n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler133(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 133');
  }
  const next = reg.totalProcessed + delta + 133n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler134(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 134');
  }
  const next = reg.totalProcessed + delta + 134n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler135(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 135');
  }
  const next = reg.totalProcessed + delta + 135n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler136(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 136');
  }
  const next = reg.totalProcessed + delta + 136n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler137(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 137');
  }
  const next = reg.totalProcessed + delta + 137n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler138(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 138');
  }
  const next = reg.totalProcessed + delta + 138n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler139(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 139');
  }
  const next = reg.totalProcessed + delta + 139n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler140(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 140');
  }
  const next = reg.totalProcessed + delta + 140n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler141(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 141');
  }
  const next = reg.totalProcessed + delta + 141n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler142(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 142');
  }
  const next = reg.totalProcessed + delta + 142n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler143(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 143');
  }
  const next = reg.totalProcessed + delta + 143n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler144(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 144');
  }
  const next = reg.totalProcessed + delta + 144n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler145(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 145');
  }
  const next = reg.totalProcessed + delta + 145n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler146(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 146');
  }
  const next = reg.totalProcessed + delta + 146n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler147(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 147');
  }
  const next = reg.totalProcessed + delta + 147n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler148(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 148');
  }
  const next = reg.totalProcessed + delta + 148n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler149(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 149');
  }
  const next = reg.totalProcessed + delta + 149n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler150(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 150');
  }
  const next = reg.totalProcessed + delta + 150n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler151(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 151');
  }
  const next = reg.totalProcessed + delta + 151n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler152(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 152');
  }
  const next = reg.totalProcessed + delta + 152n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler153(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 153');
  }
  const next = reg.totalProcessed + delta + 153n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler154(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 154');
  }
  const next = reg.totalProcessed + delta + 154n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler155(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 155');
  }
  const next = reg.totalProcessed + delta + 155n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler156(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 156');
  }
  const next = reg.totalProcessed + delta + 156n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler157(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 157');
  }
  const next = reg.totalProcessed + delta + 157n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler158(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 158');
  }
  const next = reg.totalProcessed + delta + 158n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler159(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 159');
  }
  const next = reg.totalProcessed + delta + 159n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler160(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 160');
  }
  const next = reg.totalProcessed + delta + 160n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler161(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 161');
  }
  const next = reg.totalProcessed + delta + 161n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler162(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 162');
  }
  const next = reg.totalProcessed + delta + 162n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler163(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 163');
  }
  const next = reg.totalProcessed + delta + 163n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler164(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 164');
  }
  const next = reg.totalProcessed + delta + 164n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler165(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 165');
  }
  const next = reg.totalProcessed + delta + 165n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler166(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 166');
  }
  const next = reg.totalProcessed + delta + 166n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler167(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 167');
  }
  const next = reg.totalProcessed + delta + 167n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler168(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 168');
  }
  const next = reg.totalProcessed + delta + 168n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler169(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 169');
  }
  const next = reg.totalProcessed + delta + 169n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler170(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 170');
  }
  const next = reg.totalProcessed + delta + 170n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler171(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 171');
  }
  const next = reg.totalProcessed + delta + 171n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler172(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 172');
  }
  const next = reg.totalProcessed + delta + 172n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler173(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 173');
  }
  const next = reg.totalProcessed + delta + 173n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler174(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 174');
  }
  const next = reg.totalProcessed + delta + 174n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler175(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 175');
  }
  const next = reg.totalProcessed + delta + 175n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler176(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 176');
  }
  const next = reg.totalProcessed + delta + 176n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler177(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 177');
  }
  const next = reg.totalProcessed + delta + 177n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler178(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 178');
  }
  const next = reg.totalProcessed + delta + 178n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler179(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 179');
  }
  const next = reg.totalProcessed + delta + 179n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler180(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 180');
  }
  const next = reg.totalProcessed + delta + 180n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler181(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 181');
  }
  const next = reg.totalProcessed + delta + 181n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler182(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 182');
  }
  const next = reg.totalProcessed + delta + 182n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler183(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 183');
  }
  const next = reg.totalProcessed + delta + 183n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler184(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 184');
  }
  const next = reg.totalProcessed + delta + 184n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler185(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 185');
  }
  const next = reg.totalProcessed + delta + 185n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler186(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 186');
  }
  const next = reg.totalProcessed + delta + 186n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler187(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 187');
  }
  const next = reg.totalProcessed + delta + 187n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler188(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 188');
  }
  const next = reg.totalProcessed + delta + 188n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler189(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 189');
  }
  const next = reg.totalProcessed + delta + 189n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler190(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 190');
  }
  const next = reg.totalProcessed + delta + 190n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler191(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 191');
  }
  const next = reg.totalProcessed + delta + 191n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler192(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 192');
  }
  const next = reg.totalProcessed + delta + 192n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler193(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 193');
  }
  const next = reg.totalProcessed + delta + 193n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler194(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 194');
  }
  const next = reg.totalProcessed + delta + 194n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler195(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 195');
  }
  const next = reg.totalProcessed + delta + 195n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler196(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 196');
  }
  const next = reg.totalProcessed + delta + 196n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler197(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 197');
  }
  const next = reg.totalProcessed + delta + 197n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler198(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 198');
  }
  const next = reg.totalProcessed + delta + 198n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler199(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 199');
  }
  const next = reg.totalProcessed + delta + 199n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler200(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 200');
  }
  const next = reg.totalProcessed + delta + 200n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler201(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 201');
  }
  const next = reg.totalProcessed + delta + 201n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler202(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 202');
  }
  const next = reg.totalProcessed + delta + 202n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler203(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 203');
  }
  const next = reg.totalProcessed + delta + 203n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler204(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 204');
  }
  const next = reg.totalProcessed + delta + 204n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler205(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 205');
  }
  const next = reg.totalProcessed + delta + 205n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler206(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 206');
  }
  const next = reg.totalProcessed + delta + 206n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler207(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 207');
  }
  const next = reg.totalProcessed + delta + 207n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler208(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 208');
  }
  const next = reg.totalProcessed + delta + 208n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler209(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 209');
  }
  const next = reg.totalProcessed + delta + 209n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler210(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 210');
  }
  const next = reg.totalProcessed + delta + 210n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler211(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 211');
  }
  const next = reg.totalProcessed + delta + 211n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler212(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 212');
  }
  const next = reg.totalProcessed + delta + 212n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler213(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 213');
  }
  const next = reg.totalProcessed + delta + 213n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler214(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 214');
  }
  const next = reg.totalProcessed + delta + 214n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler215(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 215');
  }
  const next = reg.totalProcessed + delta + 215n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler216(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 216');
  }
  const next = reg.totalProcessed + delta + 216n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler217(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 217');
  }
  const next = reg.totalProcessed + delta + 217n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler218(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 218');
  }
  const next = reg.totalProcessed + delta + 218n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler219(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 219');
  }
  const next = reg.totalProcessed + delta + 219n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler220(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 220');
  }
  const next = reg.totalProcessed + delta + 220n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler221(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 221');
  }
  const next = reg.totalProcessed + delta + 221n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler222(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 222');
  }
  const next = reg.totalProcessed + delta + 222n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler223(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 223');
  }
  const next = reg.totalProcessed + delta + 223n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler224(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 224');
  }
  const next = reg.totalProcessed + delta + 224n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler225(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 225');
  }
  const next = reg.totalProcessed + delta + 225n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler226(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 226');
  }
  const next = reg.totalProcessed + delta + 226n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler227(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 227');
  }
  const next = reg.totalProcessed + delta + 227n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler228(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 228');
  }
  const next = reg.totalProcessed + delta + 228n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler229(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 229');
  }
  const next = reg.totalProcessed + delta + 229n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler230(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 230');
  }
  const next = reg.totalProcessed + delta + 230n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler231(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 231');
  }
  const next = reg.totalProcessed + delta + 231n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler232(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 232');
  }
  const next = reg.totalProcessed + delta + 232n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler233(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 233');
  }
  const next = reg.totalProcessed + delta + 233n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler234(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 234');
  }
  const next = reg.totalProcessed + delta + 234n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler235(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 235');
  }
  const next = reg.totalProcessed + delta + 235n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler236(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 236');
  }
  const next = reg.totalProcessed + delta + 236n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler237(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 237');
  }
  const next = reg.totalProcessed + delta + 237n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler238(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 238');
  }
  const next = reg.totalProcessed + delta + 238n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler239(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 239');
  }
  const next = reg.totalProcessed + delta + 239n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler240(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 240');
  }
  const next = reg.totalProcessed + delta + 240n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler241(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 241');
  }
  const next = reg.totalProcessed + delta + 241n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler242(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 242');
  }
  const next = reg.totalProcessed + delta + 242n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler243(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 243');
  }
  const next = reg.totalProcessed + delta + 243n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler244(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 244');
  }
  const next = reg.totalProcessed + delta + 244n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler245(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 245');
  }
  const next = reg.totalProcessed + delta + 245n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler246(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 246');
  }
  const next = reg.totalProcessed + delta + 246n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler247(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 247');
  }
  const next = reg.totalProcessed + delta + 247n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler248(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 248');
  }
  const next = reg.totalProcessed + delta + 248n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler249(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 249');
  }
  const next = reg.totalProcessed + delta + 249n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler250(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 250');
  }
  const next = reg.totalProcessed + delta + 250n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler251(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 251');
  }
  const next = reg.totalProcessed + delta + 251n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler252(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 252');
  }
  const next = reg.totalProcessed + delta + 252n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler253(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 253');
  }
  const next = reg.totalProcessed + delta + 253n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler254(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 254');
  }
  const next = reg.totalProcessed + delta + 254n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler255(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 255');
  }
  const next = reg.totalProcessed + delta + 255n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler256(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 256');
  }
  const next = reg.totalProcessed + delta + 256n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler257(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 257');
  }
  const next = reg.totalProcessed + delta + 257n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler258(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 258');
  }
  const next = reg.totalProcessed + delta + 258n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler259(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 259');
  }
  const next = reg.totalProcessed + delta + 259n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler260(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 260');
  }
  const next = reg.totalProcessed + delta + 260n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler261(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 261');
  }
  const next = reg.totalProcessed + delta + 261n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler262(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 262');
  }
  const next = reg.totalProcessed + delta + 262n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler263(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 263');
  }
  const next = reg.totalProcessed + delta + 263n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler264(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 264');
  }
  const next = reg.totalProcessed + delta + 264n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler265(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 265');
  }
  const next = reg.totalProcessed + delta + 265n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler266(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 266');
  }
  const next = reg.totalProcessed + delta + 266n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler267(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 267');
  }
  const next = reg.totalProcessed + delta + 267n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler268(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 268');
  }
  const next = reg.totalProcessed + delta + 268n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler269(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 269');
  }
  const next = reg.totalProcessed + delta + 269n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler270(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 270');
  }
  const next = reg.totalProcessed + delta + 270n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler271(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 271');
  }
  const next = reg.totalProcessed + delta + 271n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler272(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 272');
  }
  const next = reg.totalProcessed + delta + 272n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler273(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 273');
  }
  const next = reg.totalProcessed + delta + 273n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler274(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 274');
  }
  const next = reg.totalProcessed + delta + 274n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler275(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 275');
  }
  const next = reg.totalProcessed + delta + 275n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler276(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 276');
  }
  const next = reg.totalProcessed + delta + 276n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler277(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 277');
  }
  const next = reg.totalProcessed + delta + 277n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler278(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 278');
  }
  const next = reg.totalProcessed + delta + 278n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler279(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 279');
  }
  const next = reg.totalProcessed + delta + 279n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler280(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 280');
  }
  const next = reg.totalProcessed + delta + 280n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler281(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 281');
  }
  const next = reg.totalProcessed + delta + 281n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler282(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 282');
  }
  const next = reg.totalProcessed + delta + 282n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler283(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 283');
  }
  const next = reg.totalProcessed + delta + 283n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler284(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 284');
  }
  const next = reg.totalProcessed + delta + 284n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler285(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 285');
  }
  const next = reg.totalProcessed + delta + 285n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler286(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 286');
  }
  const next = reg.totalProcessed + delta + 286n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler287(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 287');
  }
  const next = reg.totalProcessed + delta + 287n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler288(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 288');
  }
  const next = reg.totalProcessed + delta + 288n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler289(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 289');
  }
  const next = reg.totalProcessed + delta + 289n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler290(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 290');
  }
  const next = reg.totalProcessed + delta + 290n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler291(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 291');
  }
  const next = reg.totalProcessed + delta + 291n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler292(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 292');
  }
  const next = reg.totalProcessed + delta + 292n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler293(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 293');
  }
  const next = reg.totalProcessed + delta + 293n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler294(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 294');
  }
  const next = reg.totalProcessed + delta + 294n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler295(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 295');
  }
  const next = reg.totalProcessed + delta + 295n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler296(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 296');
  }
  const next = reg.totalProcessed + delta + 296n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler297(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 297');
  }
  const next = reg.totalProcessed + delta + 297n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler298(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 298');
  }
  const next = reg.totalProcessed + delta + 298n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler299(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 299');
  }
  const next = reg.totalProcessed + delta + 299n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler300(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 300');
  }
  const next = reg.totalProcessed + delta + 300n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler301(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 301');
  }
  const next = reg.totalProcessed + delta + 301n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler302(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 302');
  }
  const next = reg.totalProcessed + delta + 302n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler303(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 303');
  }
  const next = reg.totalProcessed + delta + 303n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler304(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 304');
  }
  const next = reg.totalProcessed + delta + 304n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler305(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 305');
  }
  const next = reg.totalProcessed + delta + 305n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler306(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 306');
  }
  const next = reg.totalProcessed + delta + 306n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler307(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 307');
  }
  const next = reg.totalProcessed + delta + 307n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler308(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 308');
  }
  const next = reg.totalProcessed + delta + 308n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler309(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 309');
  }
  const next = reg.totalProcessed + delta + 309n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler310(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 310');
  }
  const next = reg.totalProcessed + delta + 310n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler311(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 311');
  }
  const next = reg.totalProcessed + delta + 311n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler312(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 312');
  }
  const next = reg.totalProcessed + delta + 312n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler313(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 313');
  }
  const next = reg.totalProcessed + delta + 313n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler314(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 314');
  }
  const next = reg.totalProcessed + delta + 314n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler315(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 315');
  }
  const next = reg.totalProcessed + delta + 315n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler316(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 316');
  }
  const next = reg.totalProcessed + delta + 316n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler317(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 317');
  }
  const next = reg.totalProcessed + delta + 317n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler318(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 318');
  }
  const next = reg.totalProcessed + delta + 318n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler319(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 319');
  }
  const next = reg.totalProcessed + delta + 319n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler320(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 320');
  }
  const next = reg.totalProcessed + delta + 320n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler321(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 321');
  }
  const next = reg.totalProcessed + delta + 321n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler322(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 322');
  }
  const next = reg.totalProcessed + delta + 322n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler323(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 323');
  }
  const next = reg.totalProcessed + delta + 323n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler324(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 324');
  }
  const next = reg.totalProcessed + delta + 324n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler325(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 325');
  }
  const next = reg.totalProcessed + delta + 325n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler326(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 326');
  }
  const next = reg.totalProcessed + delta + 326n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler327(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 327');
  }
  const next = reg.totalProcessed + delta + 327n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler328(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 328');
  }
  const next = reg.totalProcessed + delta + 328n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler329(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 329');
  }
  const next = reg.totalProcessed + delta + 329n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler330(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 330');
  }
  const next = reg.totalProcessed + delta + 330n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler331(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 331');
  }
  const next = reg.totalProcessed + delta + 331n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler332(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 332');
  }
  const next = reg.totalProcessed + delta + 332n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler333(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 333');
  }
  const next = reg.totalProcessed + delta + 333n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler334(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 334');
  }
  const next = reg.totalProcessed + delta + 334n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler335(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 335');
  }
  const next = reg.totalProcessed + delta + 335n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler336(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 336');
  }
  const next = reg.totalProcessed + delta + 336n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler337(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 337');
  }
  const next = reg.totalProcessed + delta + 337n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler338(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 338');
  }
  const next = reg.totalProcessed + delta + 338n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler339(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 339');
  }
  const next = reg.totalProcessed + delta + 339n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler340(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 340');
  }
  const next = reg.totalProcessed + delta + 340n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler341(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 341');
  }
  const next = reg.totalProcessed + delta + 341n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler342(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 342');
  }
  const next = reg.totalProcessed + delta + 342n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler343(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 343');
  }
  const next = reg.totalProcessed + delta + 343n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler344(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 344');
  }
  const next = reg.totalProcessed + delta + 344n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler345(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 345');
  }
  const next = reg.totalProcessed + delta + 345n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler346(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 346');
  }
  const next = reg.totalProcessed + delta + 346n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler347(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 347');
  }
  const next = reg.totalProcessed + delta + 347n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler348(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 348');
  }
  const next = reg.totalProcessed + delta + 348n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler349(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 349');
  }
  const next = reg.totalProcessed + delta + 349n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler350(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 350');
  }
  const next = reg.totalProcessed + delta + 350n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler351(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 351');
  }
  const next = reg.totalProcessed + delta + 351n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler352(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 352');
  }
  const next = reg.totalProcessed + delta + 352n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler353(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 353');
  }
  const next = reg.totalProcessed + delta + 353n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler354(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 354');
  }
  const next = reg.totalProcessed + delta + 354n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler355(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 355');
  }
  const next = reg.totalProcessed + delta + 355n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler356(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 356');
  }
  const next = reg.totalProcessed + delta + 356n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler357(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 357');
  }
  const next = reg.totalProcessed + delta + 357n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler358(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 358');
  }
  const next = reg.totalProcessed + delta + 358n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler359(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 359');
  }
  const next = reg.totalProcessed + delta + 359n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler360(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 360');
  }
  const next = reg.totalProcessed + delta + 360n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler361(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 361');
  }
  const next = reg.totalProcessed + delta + 361n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler362(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 362');
  }
  const next = reg.totalProcessed + delta + 362n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler363(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 363');
  }
  const next = reg.totalProcessed + delta + 363n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler364(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 364');
  }
  const next = reg.totalProcessed + delta + 364n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler365(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 365');
  }
  const next = reg.totalProcessed + delta + 365n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler366(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 366');
  }
  const next = reg.totalProcessed + delta + 366n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler367(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 367');
  }
  const next = reg.totalProcessed + delta + 367n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler368(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 368');
  }
  const next = reg.totalProcessed + delta + 368n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler369(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 369');
  }
  const next = reg.totalProcessed + delta + 369n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler370(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 370');
  }
  const next = reg.totalProcessed + delta + 370n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler371(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 371');
  }
  const next = reg.totalProcessed + delta + 371n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler372(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 372');
  }
  const next = reg.totalProcessed + delta + 372n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler373(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 373');
  }
  const next = reg.totalProcessed + delta + 373n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler374(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 374');
  }
  const next = reg.totalProcessed + delta + 374n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler375(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 375');
  }
  const next = reg.totalProcessed + delta + 375n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler376(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 376');
  }
  const next = reg.totalProcessed + delta + 376n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler377(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 377');
  }
  const next = reg.totalProcessed + delta + 377n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler378(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 378');
  }
  const next = reg.totalProcessed + delta + 378n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler379(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 379');
  }
  const next = reg.totalProcessed + delta + 379n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler380(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 380');
  }
  const next = reg.totalProcessed + delta + 380n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler381(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 381');
  }
  const next = reg.totalProcessed + delta + 381n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler382(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 382');
  }
  const next = reg.totalProcessed + delta + 382n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler383(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 383');
  }
  const next = reg.totalProcessed + delta + 383n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler384(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 384');
  }
  const next = reg.totalProcessed + delta + 384n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler385(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 385');
  }
  const next = reg.totalProcessed + delta + 385n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler386(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 386');
  }
  const next = reg.totalProcessed + delta + 386n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler387(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 387');
  }
  const next = reg.totalProcessed + delta + 387n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler388(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 388');
  }
  const next = reg.totalProcessed + delta + 388n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler389(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 389');
  }
  const next = reg.totalProcessed + delta + 389n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler390(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 390');
  }
  const next = reg.totalProcessed + delta + 390n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler391(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 391');
  }
  const next = reg.totalProcessed + delta + 391n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler392(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 392');
  }
  const next = reg.totalProcessed + delta + 392n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler393(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 393');
  }
  const next = reg.totalProcessed + delta + 393n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler394(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 394');
  }
  const next = reg.totalProcessed + delta + 394n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler395(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 395');
  }
  const next = reg.totalProcessed + delta + 395n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler396(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 396');
  }
  const next = reg.totalProcessed + delta + 396n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler397(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 397');
  }
  const next = reg.totalProcessed + delta + 397n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler398(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 398');
  }
  const next = reg.totalProcessed + delta + 398n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler399(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 399');
  }
  const next = reg.totalProcessed + delta + 399n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler400(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 400');
  }
  const next = reg.totalProcessed + delta + 400n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler401(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 401');
  }
  const next = reg.totalProcessed + delta + 401n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler402(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 402');
  }
  const next = reg.totalProcessed + delta + 402n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler403(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 403');
  }
  const next = reg.totalProcessed + delta + 403n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler404(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 404');
  }
  const next = reg.totalProcessed + delta + 404n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler405(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 405');
  }
  const next = reg.totalProcessed + delta + 405n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler406(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 406');
  }
  const next = reg.totalProcessed + delta + 406n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler407(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 407');
  }
  const next = reg.totalProcessed + delta + 407n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler408(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 408');
  }
  const next = reg.totalProcessed + delta + 408n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler409(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 409');
  }
  const next = reg.totalProcessed + delta + 409n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler410(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 410');
  }
  const next = reg.totalProcessed + delta + 410n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler411(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 411');
  }
  const next = reg.totalProcessed + delta + 411n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler412(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 412');
  }
  const next = reg.totalProcessed + delta + 412n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler413(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 413');
  }
  const next = reg.totalProcessed + delta + 413n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler414(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 414');
  }
  const next = reg.totalProcessed + delta + 414n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler415(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 415');
  }
  const next = reg.totalProcessed + delta + 415n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler416(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 416');
  }
  const next = reg.totalProcessed + delta + 416n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler417(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 417');
  }
  const next = reg.totalProcessed + delta + 417n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler418(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 418');
  }
  const next = reg.totalProcessed + delta + 418n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler419(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 419');
  }
  const next = reg.totalProcessed + delta + 419n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler420(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 420');
  }
  const next = reg.totalProcessed + delta + 420n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler421(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 421');
  }
  const next = reg.totalProcessed + delta + 421n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler422(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 422');
  }
  const next = reg.totalProcessed + delta + 422n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler423(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 423');
  }
  const next = reg.totalProcessed + delta + 423n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler424(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 424');
  }
  const next = reg.totalProcessed + delta + 424n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler425(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 425');
  }
  const next = reg.totalProcessed + delta + 425n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler426(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 426');
  }
  const next = reg.totalProcessed + delta + 426n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler427(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 427');
  }
  const next = reg.totalProcessed + delta + 427n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler428(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 428');
  }
  const next = reg.totalProcessed + delta + 428n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler429(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 429');
  }
  const next = reg.totalProcessed + delta + 429n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler430(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 430');
  }
  const next = reg.totalProcessed + delta + 430n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler431(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 431');
  }
  const next = reg.totalProcessed + delta + 431n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler432(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 432');
  }
  const next = reg.totalProcessed + delta + 432n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler433(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 433');
  }
  const next = reg.totalProcessed + delta + 433n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler434(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 434');
  }
  const next = reg.totalProcessed + delta + 434n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler435(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 435');
  }
  const next = reg.totalProcessed + delta + 435n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler436(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 436');
  }
  const next = reg.totalProcessed + delta + 436n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler437(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 437');
  }
  const next = reg.totalProcessed + delta + 437n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler438(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 438');
  }
  const next = reg.totalProcessed + delta + 438n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler439(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 439');
  }
  const next = reg.totalProcessed + delta + 439n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler440(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 440');
  }
  const next = reg.totalProcessed + delta + 440n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler441(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 441');
  }
  const next = reg.totalProcessed + delta + 441n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler442(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 442');
  }
  const next = reg.totalProcessed + delta + 442n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler443(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 443');
  }
  const next = reg.totalProcessed + delta + 443n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler444(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 444');
  }
  const next = reg.totalProcessed + delta + 444n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler445(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 445');
  }
  const next = reg.totalProcessed + delta + 445n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler446(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 446');
  }
  const next = reg.totalProcessed + delta + 446n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler447(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 447');
  }
  const next = reg.totalProcessed + delta + 447n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler448(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 448');
  }
  const next = reg.totalProcessed + delta + 448n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler449(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 449');
  }
  const next = reg.totalProcessed + delta + 449n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler450(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 450');
  }
  const next = reg.totalProcessed + delta + 450n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler451(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 451');
  }
  const next = reg.totalProcessed + delta + 451n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler452(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 452');
  }
  const next = reg.totalProcessed + delta + 452n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler453(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 453');
  }
  const next = reg.totalProcessed + delta + 453n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler454(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 454');
  }
  const next = reg.totalProcessed + delta + 454n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler455(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 455');
  }
  const next = reg.totalProcessed + delta + 455n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler456(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 456');
  }
  const next = reg.totalProcessed + delta + 456n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler457(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 457');
  }
  const next = reg.totalProcessed + delta + 457n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler458(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 458');
  }
  const next = reg.totalProcessed + delta + 458n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler459(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 459');
  }
  const next = reg.totalProcessed + delta + 459n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler460(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 460');
  }
  const next = reg.totalProcessed + delta + 460n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler461(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 461');
  }
  const next = reg.totalProcessed + delta + 461n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler462(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 462');
  }
  const next = reg.totalProcessed + delta + 462n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler463(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 463');
  }
  const next = reg.totalProcessed + delta + 463n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler464(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 464');
  }
  const next = reg.totalProcessed + delta + 464n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler465(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 465');
  }
  const next = reg.totalProcessed + delta + 465n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler466(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 466');
  }
  const next = reg.totalProcessed + delta + 466n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler467(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 467');
  }
  const next = reg.totalProcessed + delta + 467n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler468(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 468');
  }
  const next = reg.totalProcessed + delta + 468n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler469(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 469');
  }
  const next = reg.totalProcessed + delta + 469n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler470(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 470');
  }
  const next = reg.totalProcessed + delta + 470n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler471(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 471');
  }
  const next = reg.totalProcessed + delta + 471n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler472(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 472');
  }
  const next = reg.totalProcessed + delta + 472n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler473(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 473');
  }
  const next = reg.totalProcessed + delta + 473n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler474(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 474');
  }
  const next = reg.totalProcessed + delta + 474n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler475(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 475');
  }
  const next = reg.totalProcessed + delta + 475n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler476(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 476');
  }
  const next = reg.totalProcessed + delta + 476n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler477(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 477');
  }
  const next = reg.totalProcessed + delta + 477n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler478(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 478');
  }
  const next = reg.totalProcessed + delta + 478n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler479(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 479');
  }
  const next = reg.totalProcessed + delta + 479n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler480(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 480');
  }
  const next = reg.totalProcessed + delta + 480n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler481(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 481');
  }
  const next = reg.totalProcessed + delta + 481n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler482(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 482');
  }
  const next = reg.totalProcessed + delta + 482n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler483(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 483');
  }
  const next = reg.totalProcessed + delta + 483n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler484(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 484');
  }
  const next = reg.totalProcessed + delta + 484n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler485(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 485');
  }
  const next = reg.totalProcessed + delta + 485n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler486(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 486');
  }
  const next = reg.totalProcessed + delta + 486n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler487(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 487');
  }
  const next = reg.totalProcessed + delta + 487n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler488(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 488');
  }
  const next = reg.totalProcessed + delta + 488n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler489(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 489');
  }
  const next = reg.totalProcessed + delta + 489n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler490(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 490');
  }
  const next = reg.totalProcessed + delta + 490n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler491(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 491');
  }
  const next = reg.totalProcessed + delta + 491n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler492(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 492');
  }
  const next = reg.totalProcessed + delta + 492n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler493(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 493');
  }
  const next = reg.totalProcessed + delta + 493n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler494(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 494');
  }
  const next = reg.totalProcessed + delta + 494n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler495(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 495');
  }
  const next = reg.totalProcessed + delta + 495n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler496(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 496');
  }
  const next = reg.totalProcessed + delta + 496n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler497(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 497');
  }
  const next = reg.totalProcessed + delta + 497n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler498(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 498');
  }
  const next = reg.totalProcessed + delta + 498n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler499(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 499');
  }
  const next = reg.totalProcessed + delta + 499n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler500(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 500');
  }
  const next = reg.totalProcessed + delta + 500n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler501(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 501');
  }
  const next = reg.totalProcessed + delta + 501n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler502(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 502');
  }
  const next = reg.totalProcessed + delta + 502n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler503(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 503');
  }
  const next = reg.totalProcessed + delta + 503n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler504(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 504');
  }
  const next = reg.totalProcessed + delta + 504n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler505(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 505');
  }
  const next = reg.totalProcessed + delta + 505n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler506(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 506');
  }
  const next = reg.totalProcessed + delta + 506n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler507(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 507');
  }
  const next = reg.totalProcessed + delta + 507n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler508(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 508');
  }
  const next = reg.totalProcessed + delta + 508n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler509(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 509');
  }
  const next = reg.totalProcessed + delta + 509n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler510(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 510');
  }
  const next = reg.totalProcessed + delta + 510n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler511(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 511');
  }
  const next = reg.totalProcessed + delta + 511n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler512(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 512');
  }
  const next = reg.totalProcessed + delta + 512n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler513(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 513');
  }
  const next = reg.totalProcessed + delta + 513n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler514(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 514');
  }
  const next = reg.totalProcessed + delta + 514n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler515(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 515');
  }
  const next = reg.totalProcessed + delta + 515n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler516(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 516');
  }
  const next = reg.totalProcessed + delta + 516n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler517(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 517');
  }
  const next = reg.totalProcessed + delta + 517n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler518(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 518');
  }
  const next = reg.totalProcessed + delta + 518n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler519(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 519');
  }
  const next = reg.totalProcessed + delta + 519n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler520(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 520');
  }
  const next = reg.totalProcessed + delta + 520n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler521(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 521');
  }
  const next = reg.totalProcessed + delta + 521n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler522(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 522');
  }
  const next = reg.totalProcessed + delta + 522n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler523(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 523');
  }
  const next = reg.totalProcessed + delta + 523n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler524(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 524');
  }
  const next = reg.totalProcessed + delta + 524n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler525(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 525');
  }
  const next = reg.totalProcessed + delta + 525n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler526(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 526');
  }
  const next = reg.totalProcessed + delta + 526n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler527(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 527');
  }
  const next = reg.totalProcessed + delta + 527n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler528(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 528');
  }
  const next = reg.totalProcessed + delta + 528n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler529(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 529');
  }
  const next = reg.totalProcessed + delta + 529n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler530(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 530');
  }
  const next = reg.totalProcessed + delta + 530n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler531(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 531');
  }
  const next = reg.totalProcessed + delta + 531n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler532(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 532');
  }
  const next = reg.totalProcessed + delta + 532n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler533(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 533');
  }
  const next = reg.totalProcessed + delta + 533n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler534(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 534');
  }
  const next = reg.totalProcessed + delta + 534n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler535(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 535');
  }
  const next = reg.totalProcessed + delta + 535n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler536(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 536');
  }
  const next = reg.totalProcessed + delta + 536n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler537(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 537');
  }
  const next = reg.totalProcessed + delta + 537n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler538(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 538');
  }
  const next = reg.totalProcessed + delta + 538n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler539(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 539');
  }
  const next = reg.totalProcessed + delta + 539n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler540(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 540');
  }
  const next = reg.totalProcessed + delta + 540n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler541(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 541');
  }
  const next = reg.totalProcessed + delta + 541n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler542(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 542');
  }
  const next = reg.totalProcessed + delta + 542n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler543(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 543');
  }
  const next = reg.totalProcessed + delta + 543n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler544(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 544');
  }
  const next = reg.totalProcessed + delta + 544n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler545(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 545');
  }
  const next = reg.totalProcessed + delta + 545n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler546(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 546');
  }
  const next = reg.totalProcessed + delta + 546n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler547(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 547');
  }
  const next = reg.totalProcessed + delta + 547n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler548(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 548');
  }
  const next = reg.totalProcessed + delta + 548n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler549(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 549');
  }
  const next = reg.totalProcessed + delta + 549n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler550(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 550');
  }
  const next = reg.totalProcessed + delta + 550n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler551(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 551');
  }
  const next = reg.totalProcessed + delta + 551n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler552(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 552');
  }
  const next = reg.totalProcessed + delta + 552n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler553(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 553');
  }
  const next = reg.totalProcessed + delta + 553n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler554(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 554');
  }
  const next = reg.totalProcessed + delta + 554n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler555(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 555');
  }
  const next = reg.totalProcessed + delta + 555n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler556(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 556');
  }
  const next = reg.totalProcessed + delta + 556n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler557(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 557');
  }
  const next = reg.totalProcessed + delta + 557n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler558(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 558');
  }
  const next = reg.totalProcessed + delta + 558n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler559(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 559');
  }
  const next = reg.totalProcessed + delta + 559n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler560(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 560');
  }
  const next = reg.totalProcessed + delta + 560n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler561(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 561');
  }
  const next = reg.totalProcessed + delta + 561n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler562(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 562');
  }
  const next = reg.totalProcessed + delta + 562n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler563(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 563');
  }
  const next = reg.totalProcessed + delta + 563n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler564(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 564');
  }
  const next = reg.totalProcessed + delta + 564n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler565(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 565');
  }
  const next = reg.totalProcessed + delta + 565n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler566(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 566');
  }
  const next = reg.totalProcessed + delta + 566n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler567(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 567');
  }
  const next = reg.totalProcessed + delta + 567n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler568(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 568');
  }
  const next = reg.totalProcessed + delta + 568n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler569(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 569');
  }
  const next = reg.totalProcessed + delta + 569n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler570(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 570');
  }
  const next = reg.totalProcessed + delta + 570n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler571(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 571');
  }
  const next = reg.totalProcessed + delta + 571n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler572(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 572');
  }
  const next = reg.totalProcessed + delta + 572n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler573(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 573');
  }
  const next = reg.totalProcessed + delta + 573n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler574(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 574');
  }
  const next = reg.totalProcessed + delta + 574n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler575(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 575');
  }
  const next = reg.totalProcessed + delta + 575n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler576(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 576');
  }
  const next = reg.totalProcessed + delta + 576n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler577(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 577');
  }
  const next = reg.totalProcessed + delta + 577n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler578(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 578');
  }
  const next = reg.totalProcessed + delta + 578n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler579(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 579');
  }
  const next = reg.totalProcessed + delta + 579n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler580(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 580');
  }
  const next = reg.totalProcessed + delta + 580n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler581(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 581');
  }
  const next = reg.totalProcessed + delta + 581n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler582(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 582');
  }
  const next = reg.totalProcessed + delta + 582n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler583(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 583');
  }
  const next = reg.totalProcessed + delta + 583n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler584(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 584');
  }
  const next = reg.totalProcessed + delta + 584n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler585(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 585');
  }
  const next = reg.totalProcessed + delta + 585n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler586(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 586');
  }
  const next = reg.totalProcessed + delta + 586n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler587(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 587');
  }
  const next = reg.totalProcessed + delta + 587n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler588(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 588');
  }
  const next = reg.totalProcessed + delta + 588n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler589(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 589');
  }
  const next = reg.totalProcessed + delta + 589n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler590(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 590');
  }
  const next = reg.totalProcessed + delta + 590n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler591(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 591');
  }
  const next = reg.totalProcessed + delta + 591n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler592(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 592');
  }
  const next = reg.totalProcessed + delta + 592n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler593(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 593');
  }
  const next = reg.totalProcessed + delta + 593n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler594(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 594');
  }
  const next = reg.totalProcessed + delta + 594n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler595(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 595');
  }
  const next = reg.totalProcessed + delta + 595n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler596(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 596');
  }
  const next = reg.totalProcessed + delta + 596n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler597(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 597');
  }
  const next = reg.totalProcessed + delta + 597n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler598(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 598');
  }
  const next = reg.totalProcessed + delta + 598n;
  reg.totalProcessed = next;
  return next;
}

export function largeHandler599(reg: LargeStateRegistry, delta: bigint): bigint {
  if (reg.paused) {
    throw new Error('paused at handler 599');
  }
  const next = reg.totalProcessed + delta + 599n;
  reg.totalProcessed = next;
  return next;
}

export function processLargeBatch(reg: LargeStateRegistry, caller: string): bigint {
  if (caller !== reg.operator) {
    throw new Error('only operator');
  }
  let acc = largeHandler000(reg, 1n);
  acc = largeHandler001(reg, acc);
  acc = largeHandler599(reg, acc);
  return acc;
}
