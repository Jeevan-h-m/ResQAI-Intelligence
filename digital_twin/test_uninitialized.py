from digital_twin.updater import update_resource


try:
    update_resource("RES001", 2)

except RuntimeError as error:
    print("Uninitialized state correctly rejected:")
    print(error)