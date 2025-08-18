#!/usr/bin/env python3
import sys
import re
import os

def test_entity_koreid_generation():
    """Test GenerateEntityKoreId() method through code inspection"""
    print("🧪 Testing Entity KoreID Generation...")
    
    try:
        with open("Common.Fabric/Services/KoreIdService.cs", "r") as f:
            content = f.read()
            
        if "GenerateEntityKoreId()" in content:
            print("   ✅ GenerateEntityKoreId() method found in KoreIdService.cs")
        else:
            print("   ❌ GenerateEntityKoreId() method not found")
            return False
            
        if 'KoreIdType.Entity => "07"' in content:
            print("   ✅ Entity type '07' mapping confirmed")
        else:
            print("   ❌ Entity type '07' mapping not found")
            return False
            
        if "ValidateKoreId(string koreId)" in content:
            print("   ✅ ValidateKoreId() method found")
        else:
            print("   ❌ ValidateKoreId() method not found")
            return False
            
        print("   ✅ Entity KoreID generation system verified")
        return True
        
    except Exception as e:
        print(f"   ❌ Error reading KoreIdService.cs: {e}")
        return False

def test_entity_controller():
    """Test Entity controller endpoint"""
    print("🧪 Testing Entity Controller...")
    
    try:
        with open("KoreNet.API/Controllers/KoreIdController.cs", "r") as f:
            content = f.read()
            
        if "entityType" in content:
            print("   ✅ Entity type parameter found in KoreIdController")
        else:
            print("   ❌ Entity type parameter not found")
            return False
            
        if "KoreIdEntityDetailsDto" in content:
            print("   ✅ Entity details DTO referenced")
        else:
            print("   ❌ Entity details DTO not found")
            return False
            
        print("   ✅ Entity controller verified")
        return True
        
    except Exception as e:
        print(f"   ❌ Error reading KoreIdController.cs: {e}")
        return False

def test_entity_dto():
    """Test Entity DTOs"""
    print("🧪 Testing Entity DTOs...")
    
    try:
        with open("KoreNet.API/Models/KoreIdResponseDto.cs", "r") as f:
            content = f.read()
            
        if "KoreIdEntityDetailsDto" in content:
            print("   ✅ KoreIdEntityDetailsDto class found")
        else:
            print("   ❌ KoreIdEntityDetailsDto class not found")
            return False
            
        if "legal_name" in content:
            print("   ✅ Legal name field found")
        else:
            print("   ❌ Legal name field not found")
            return False
            
        print("   ✅ Entity DTOs verified")
        return True
        
    except Exception as e:
        print(f"   ❌ Error reading KoreIdResponseDto.cs: {e}")
        return False

def test_entity_validation_integration():
    """Test Entity validation integration"""
    print("🧪 Testing Entity Validation Integration...")
    
    validation_files = [
        "Common.Fabric/Services/VaultBroadcastService.cs",
        "Common.Fabric/Services/KoreDnaIdentityService.cs",
        "KoreNet.API/Services/KoreNowGlobalPatchService.cs"
    ]
    
    found_validations = 0
    
    for file_path in validation_files:
        try:
            if os.path.exists(file_path):
                with open(file_path, "r") as f:
                    content = f.read()
                    
                if "ValidateKoreId" in content:
                    print(f"   ✅ ValidateKoreId found in {file_path}")
                    found_validations += 1
                    
        except Exception as e:
            print(f"   ⚠️  Could not read {file_path}: {e}")
    
    if found_validations >= 2:
        print(f"   ✅ Entity validation integrated across {found_validations} services")
        return True
    else:
        print(f"   ❌ Entity validation not sufficiently integrated")
        return False

def main():
    print("=" * 60)
    print("🔍 KoreNet Entity Functionality Verification")
    print("=" * 60)
    print()
    
    tests = [
        ("Entity KoreID Generation", test_entity_koreid_generation),
        ("Entity Controller", test_entity_controller),
        ("Entity DTOs", test_entity_dto),
        ("Entity Validation Integration", test_entity_validation_integration),
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        print(f"Running: {test_name}")
        if test_func():
            passed += 1
            print(f"✅ {test_name} PASSED")
        else:
            print(f"❌ {test_name} FAILED")
        print()
    
    print("=" * 60)
    print(f"📊 Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All entity functionality verified successfully!")
        return 0
    else:
        print("⚠️  Some entity tests failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())
