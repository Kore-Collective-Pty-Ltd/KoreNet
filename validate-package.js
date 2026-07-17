const fs = require('fs');
const path = require('path');

try {
    const filePath = path.join(process.cwd(), 'package.json'); // Change filename if needed
    const fileContent = fs.readFileSync(filePath, 'utf-8');

    if (!fileContent.trim()) {
        throw new Error('File is empty or contains only whitespace.');
    }

    JSON.parse(fileContent);
    console.log('✅ JSON is valid and parsed successfully.');
} catch (error) {
    if (error instanceof SyntaxError) {
        console.error('❌ Invalid JSON format:', error.message);
    } else {
        console.error('❌ Error reading file:', error.message);
    }
}