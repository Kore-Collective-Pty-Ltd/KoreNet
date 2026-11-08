/** @type {import('jest').Config} */
module.exports = {
  preset: 'ts-jest',
  setupFiles: ['<rootDir>/jest.imageContents.js'],
  testEnvironment: 'node',
  testMatch: ['<rootDir>/src/**/*.test.ts'],
  moduleNameMapper: {
    '^(\\.{1,2}/.*)\\.js$': '$1',
  },
};
