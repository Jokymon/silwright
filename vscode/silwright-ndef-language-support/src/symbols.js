const DECLARATION_PATTERN =
  /^\s*(?:node|trait|choice|enum)\s+([A-Za-z_][A-Za-z0-9_]*)\b/gm;
const FIELD_TYPE_PATTERN =
  /^[ \t]*[A-Za-z_][A-Za-z0-9_]*[ \t]*:[ \t]*(?:fixed(?=[ \t*?])[ \t]*)?[*?]?[ \t]*([A-Za-z_][A-Za-z0-9_]*)(?=[ \t]*\r?$)/gm;
const CHOICE_BLOCK_PATTERN =
  /^[ \t]*choice[ \t]+[A-Za-z_][A-Za-z0-9_]*(?:[ \t]+allwith[ \t]+[A-Za-z_][A-Za-z0-9_]*(?:[ \t]*,[ \t]*[A-Za-z_][A-Za-z0-9_]*)*)?[ \t]*\r?\n(?<body>[\s\S]*?)^[ \t]*end\b/gm;
const TRAIT_LIST_PATTERN =
  /^[ \t]*(?:node[ \t]+[A-Za-z_][A-Za-z0-9_]*[ \t]+with|choice[ \t]+[A-Za-z_][A-Za-z0-9_]*[ \t]+allwith)[ \t]+(?<traits>[A-Za-z_][A-Za-z0-9_]*(?:[ \t]*,[ \t]*[A-Za-z_][A-Za-z0-9_]*)*)/gm;
const NAME_PATTERN = /[A-Za-z_][A-Za-z0-9_]*/g;
const BACKEND_MAPPING_PATTERN = /^\s*([A-Za-z_][A-Za-z0-9_]*)\s*:/gm;
const STRUCTURED_DECLARATION_PATTERN = /^\s*(?:node|trait)\s+([A-Za-z_][A-Za-z0-9_]*)\b/;
const FIELD_NAME_PATTERN = /^\s*([A-Za-z_][A-Za-z0-9_]*)\s*:/d;
const ADDED_FIELD_PATTERN =
  /^\s*([A-Za-z_][A-Za-z0-9_]*)\s*\.\s*([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(?:fixed(?=\s|[*?])\s*)?[*?]?\s*([A-Za-z_][A-Za-z0-9_]*)\s*$/d;
const APPLIED_FIELD_PATTERN =
  /^\s*([A-Za-z_][A-Za-z0-9_]*)\s*\.\s*([A-Za-z_][A-Za-z0-9_]*)\s*$/d;

/**
 * Find type declarations in an NDEF document.
 *
 * Offsets refer to the declaration name, not the declaration keyword.
 * The first declaration wins when malformed input contains duplicate names.
 *
 * @param {string} text
 * @returns {Map<string, {start: number, end: number}>}
 */
function findDeclarations(text) {
  const declarations = new Map();
  let match;

  while ((match = DECLARATION_PATTERN.exec(text)) !== null) {
    const name = match[1];
    if (declarations.has(name)) {
      continue;
    }

    const nameOffset = match[0].lastIndexOf(name);
    const start = match.index + nameOffset;
    declarations.set(name, { start, end: start + name.length });
  }

  return declarations;
}

/**
 * Find field type references in an NDEF document.
 *
 * Offsets refer to the referenced type name, not the complete field.
 *
 * @param {string} text
 * @returns {Array<{name: string, start: number, end: number}>}
 */
function findFieldTypeReferences(text) {
  const references = [];
  let match;

  while ((match = FIELD_TYPE_PATTERN.exec(stripNdefComments(text))) !== null) {
    const name = match[1];
    const nameOffset = match[0].lastIndexOf(name);
    const start = match.index + nameOffset;
    references.push({ name, start, end: start + name.length });
  }

  return references;
}

/**
 * Find choice alternative references in an NDEF document.
 *
 * Offsets refer to the referenced alternative name.
 *
 * @param {string} text
 * @returns {Array<{name: string, start: number, end: number, kind: "choiceAlternative"}>}
 */
function findChoiceAlternativeReferences(text) {
  const references = [];
  const stripped = stripNdefComments(text);
  let blockMatch;

  while ((blockMatch = CHOICE_BLOCK_PATTERN.exec(stripped)) !== null) {
    const body = blockMatch.groups.body;
    const bodyStart = blockMatch.index + blockMatch[0].indexOf(body);
    let nameMatch;

    NAME_PATTERN.lastIndex = 0;
    while ((nameMatch = NAME_PATTERN.exec(body)) !== null) {
      const name = nameMatch[0];
      const start = bodyStart + nameMatch.index;
      references.push({
        name,
        start,
        end: start + name.length,
        kind: "choiceAlternative",
      });
    }
  }

  return references;
}

/**
 * Find trait references in node `with` and choice `allwith` lists.
 *
 * @param {string} text
 * @returns {Array<{name: string, start: number, end: number, kind: "trait"}>}
 */
function findTraitReferences(text) {
  const references = [];
  const stripped = stripNdefComments(text);
  let listMatch;

  while ((listMatch = TRAIT_LIST_PATTERN.exec(stripped)) !== null) {
    const traits = listMatch.groups.traits;
    const traitsStart = listMatch.index + listMatch[0].lastIndexOf(traits);
    let nameMatch;

    NAME_PATTERN.lastIndex = 0;
    while ((nameMatch = NAME_PATTERN.exec(traits)) !== null) {
      const name = nameMatch[0];
      const start = traitsStart + nameMatch.index;
      references.push({ name, start, end: start + name.length, kind: "trait" });
    }
  }

  return references;
}

/**
 * Find all type references in an NDEF document that editor features should resolve.
 *
 * @param {string} text
 * @returns {Array<{name: string, start: number, end: number, kind: "field" | "choiceAlternative" | "trait"}>}
 */
function findTypeReferences(text) {
  return [
    ...findFieldTypeReferences(text).map((reference) => ({
      ...reference,
      kind: "field",
    })),
    ...findChoiceAlternativeReferences(text),
    ...findTraitReferences(text),
  ].sort((left, right) => left.start - right.start);
}

/**
 * Resolve a local type reference at an offset to its declaration.
 *
 * @param {string} text
 * @param {number} offset
 * @returns {{name: string, start: number, end: number} | undefined}
 */
function findLocalDefinitionAtOffset(text, offset) {
  const declarations = findDeclarations(text);
  const reference = findTypeReferences(text).find(
    (candidate) => candidate.start <= offset && offset < candidate.end,
  );
  if (reference) {
    const declaration = declarations.get(reference.name);
    return declaration ? { name: reference.name, ...declaration } : undefined;
  }

  for (const [name, declaration] of declarations) {
    if (declaration.start <= offset && offset < declaration.end) {
      return { name, ...declaration };
    }
  }
  return undefined;
}

function findFieldDeclaration(text, ownerName, fieldName) {
  let owner;
  for (const { 0: line, index } of stripNdefComments(text).matchAll(/^[^\r\n]+/gm)) {
    const header = STRUCTURED_DECLARATION_PATTERN.exec(line);
    if (header) {
      owner = header[1];
    } else if (/^\s*end\s*$/.test(line)) {
      owner = undefined;
    } else if (owner === ownerName) {
      const field = FIELD_NAME_PATTERN.exec(line);
      if (field?.[1] === fieldName) {
        const [start, end] = field.indices[1];
        return { start: index + start, end: index + end };
      }
    }
  }
  return undefined;
}

/**
 * Resolve a NIMPL field use or type reference at the cursor. Fields added in the
 * implementation can be declared in any add-fields block.
 */
function findNimplReferenceAtOffset(text, offset) {
  const addedFields = new Map();
  let section;
  let reference;

  for (const { 0: line, index } of stripNdefComments(text).matchAll(/^[^\r\n]+/gm)) {
    if (/^\s*add\s+fields\s*$/.test(line)) {
      section = "add";
    } else if (/^\s*apply\s+.*\s+for\s*$/.test(line)) {
      section = "apply";
    } else if (/^\s*end\s*$/.test(line)) {
      section = undefined;
    } else if (section === "add") {
      const field = ADDED_FIELD_PATTERN.exec(line);
      if (field) {
        const [, owner, name, type] = field;
        const [nameStart, nameEnd] = field.indices[2];
        const key = `${owner}.${name}`;
        if (!addedFields.has(key)) {
          addedFields.set(key, { start: index + nameStart, end: index + nameEnd });
        }
        const [typeStart, typeEnd] = field.indices[3];
        if (index + typeStart <= offset && offset < index + typeEnd) {
          return { kind: "type", name: type };
        }
      }
    } else if (section === "apply") {
      const field = APPLIED_FIELD_PATTERN.exec(line);
      if (field) {
        const [, owner, name] = field;
        const [start, end] = field.indices[2];
        if (index + start <= offset && offset < index + end) {
          reference = { kind: "field", owner, name };
        }
      }
    }
  }

  if (reference) {
    const declaration = addedFields.get(`${reference.owner}.${reference.name}`);
    return declaration ? { kind: "local", declaration } : reference;
  }
  return undefined;
}

/**
 * Find C++ backend map type mappings.
 *
 * Offsets refer to the mapped Silwright type name.
 *
 * @param {string} text
 * @returns {Map<string, {start: number, end: number}>}
 */
function findBackendMappings(text) {
  const mappings = new Map();
  let match;

  while ((match = BACKEND_MAPPING_PATTERN.exec(stripMapComments(text))) !== null) {
    const name = match[1];
    if (mappings.has(name)) {
      continue;
    }

    const nameOffset = match[0].indexOf(name);
    const start = match.index + nameOffset;
    mappings.set(name, { start, end: start + name.length });
  }

  return mappings;
}

/**
 * @param {string} text
 * @returns {string}
 */
function stripNdefComments(text) {
  return text.replace(/\/\/[^\r\n]*/g, (match) => " ".repeat(match.length));
}

/**
 * @param {string} text
 * @returns {string}
 */
function stripMapComments(text) {
  return text.replace(/#[^\r\n]*/g, (match) => " ".repeat(match.length));
}

module.exports = {
  findBackendMappings,
  findChoiceAlternativeReferences,
  findDeclarations,
  findFieldDeclaration,
  findFieldTypeReferences,
  findLocalDefinitionAtOffset,
  findNimplReferenceAtOffset,
  findTraitReferences,
  findTypeReferences,
};
