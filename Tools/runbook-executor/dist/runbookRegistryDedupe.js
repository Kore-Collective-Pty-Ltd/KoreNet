"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.dedupeRunbookRegistrations = dedupeRunbookRegistrations;
function field(entry, name) {
    return entry[name];
}
function stringField(entry, name) {
    const value = field(entry, name);
    return typeof value === 'string' && value.length > 0 ? value : undefined;
}
function registrationQuality(entry) {
    let score = 0;
    switch (stringField(entry, 'implementationStatus')) {
        case 'READY':
            score += 100;
            break;
        case 'PENDING':
            score -= 30;
            break;
        case 'BLOCKED_IMPLEMENTATION_NOT_BUILT':
            score -= 60;
            break;
        case 'AUTHORED_INERT':
            score -= 80;
            break;
    }
    if (field(entry, 'executable') === true)
        score += 20;
    if (field(entry, 'executable') === false)
        score -= 20;
    const executionPath = stringField(entry, 'executionPath');
    if (executionPath === 'registration-only')
        score -= 50;
    else if (executionPath)
        score += 30;
    if (stringField(entry, 'scriptPath'))
        score += 10;
    if (field(entry, 'directExecutionSupported') === true)
        score += 5;
    if (stringField(entry, 'specPath'))
        score += 2;
    if (field(entry, 'registered') === true)
        score += 1;
    // When two rows are otherwise equivalent, keep the fuller registration rather
    // than a sparse merge artifact. The fraction can never outweigh one quality point.
    score += Math.min(Object.keys(entry).length, 100) / 1000;
    return score;
}
/**
 * Canonicalizes the inventory view for exact runbookId collisions. Concrete
 * READY/bound registrations outrank registration-only, pending, sparse, or
 * stale rows; equal-quality rows keep first-seen order. The winning row is
 * then enriched only with fields it does not already define, so a sparse
 * registry shadow cannot erase the executable binding or spec metadata carried
 * by a suppressed duplicate. Conflicting winner values always win. Entries
 * keyed only by runbookIdPattern are not collapsed because they describe
 * templates rather than a concrete registered runbook.
 */
function dedupeRunbookRegistrations(entries) {
    const groups = new Map();
    const unkeyedIndexes = new Set();
    entries.forEach((entry, index) => {
        const runbookId = stringField(entry, 'runbookId');
        if (!runbookId) {
            unkeyedIndexes.add(index);
            return;
        }
        const candidate = { index, entry, score: registrationQuality(entry) };
        const group = groups.get(runbookId);
        if (group)
            group.push(candidate);
        else
            groups.set(runbookId, [candidate]);
    });
    const winners = new Map();
    const duplicates = [];
    for (const [runbookId, group] of groups) {
        if (group.length === 1) {
            winners.set(group[0].index, { runbookId, entry: group[0].entry });
            continue;
        }
        let best = group[0];
        for (const candidate of group.slice(1)) {
            if (candidate.score > best.score)
                best = candidate;
        }
        const suppressed = group
            .filter((candidate) => candidate.index !== best.index)
            .sort((left, right) => right.score - left.score || left.index - right.index);
        const merged = { ...best.entry };
        const mergedFields = new Set();
        for (const candidate of suppressed) {
            for (const [key, value] of Object.entries(candidate.entry)) {
                const existing = merged[key];
                if ((existing === undefined || existing === '') && value !== undefined && value !== '') {
                    merged[key] = value;
                    mergedFields.add(key);
                }
            }
        }
        winners.set(best.index, { runbookId, entry: merged });
        duplicates.push({
            runbookId,
            keptIndex: best.index,
            suppressedIndexes: suppressed.map((candidate) => candidate.index),
            keptImplementationStatus: stringField(best.entry, 'implementationStatus'),
            suppressedImplementationStatuses: suppressed.map((candidate) => stringField(candidate.entry, 'implementationStatus')),
            keptExecutionPath: stringField(best.entry, 'executionPath'),
            suppressedExecutionPaths: suppressed.map((candidate) => stringField(candidate.entry, 'executionPath')),
            mergedFields: [...mergedFields].sort(),
        });
    }
    const runbooks = entries
        .map((entry, index) => winners.get(index)?.entry ?? entry)
        .filter((_, index) => unkeyedIndexes.has(index) || winners.has(index));
    duplicates.sort((left, right) => left.runbookId.localeCompare(right.runbookId));
    return {
        runbooks,
        duplicateRunbookIds: duplicates.map((duplicate) => duplicate.runbookId),
        suppressedRegistrationCount: duplicates.reduce((total, duplicate) => total + duplicate.suppressedIndexes.length, 0),
        suppressedDuplicates: duplicates,
    };
}
//# sourceMappingURL=runbookRegistryDedupe.js.map